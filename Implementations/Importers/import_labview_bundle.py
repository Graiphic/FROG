# SPDX-License-Identifier: Apache-2.0
"""Stage a bounded set of saved VI dependencies for editable FROG projection."""

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from html import escape
from itertools import groupby
import json
import os
from pathlib import Path

from import_labview_interfaces import (
    match_call, read_call_links, read_connector, read_dependencies, read_project_dependencies, resolve_local_path,
)
from import_labview_profile import ProfileRefusal, TYPES, bounds, decode_constant_value, require, vi_document_path


_PATTERNS_BY_ROW = {1: "pattern_04", 2: "pattern_06", 3: "pattern_12", 4: "pattern_16",
                    5: "pattern_35", 6: "pattern_35"}
# GS pattern 35 enumerates all cells row-major, including its eight interior cells.
_SIX_ROW_SIDES = ((1, 7, 9, 11, 17, 19), (6, 8, 10, 16, 18, 20))
_CALL_CLASSES = {"iUse", "polyIUse"}
_MATRIX_CONVERSIONS = {b"Array To Matrix.vi": b"Array To Matrix - RA2.vi",
                       b"Matrix To Array.vi": b"Matrix To Array - RM.vi"}
_MATRIX_DIRECTORY = (b"<vilib>", b"Analysis", b"Matrix", b"Numeric", b"Conversions")
_RANDOM_RANGE_PATH = (b"<vilib>", b"numeric", b"Random Number (Range).vi")
_CHECKSUM_PATH = (b"<vilib>", b"security", b"Message Digest", b"API", b"Byte Array Checksum.vi")
_CHECKSUM_LIBRARY = b"NI_Message Digest API.lvlib"
_CHECKSUM_INSTANCES = {
    alg.encode("ascii").replace(b"/", b"-") + b" Byte Array Checksum.vi": alg
    for alg in ("SHA-224", "SHA-256", "SHA-384", "SHA-512", "SHA-512/224", "SHA-512/256",
                "SHA3-224", "SHA3-256", "SHA3-384", "SHA3-512")
}
_RANDOM_RANGE_INSTANCES = {
    b"Random Number (Range) DBL.vi": ("f64", 2560),
    b"Random Number (Range) I64.vi": ("i64", 2560),
    b"Random Number (Range) U64.vi": ("u64", 2048),
}
_ERROR_CLUSTER = 'cluster<"status":bool,"code":i32,"source":string>'
_SET_OPERATIONS = {
    b"Set Cartesian Product.vim": "collection.set.cartesian_product",
    b"Set Difference.vim": "collection.set.difference",
    b"Set Intersection.vim": "collection.set.intersection",
    b"Set Symmetric Difference.vim": "collection.set.symmetric_difference",
    b"Set Union.vim": "collection.set.union",
}
_ARRAY_UPDATES = {b"Increment Array Element.vim": "numeric.increment",
                  b"Decrement Array Element.vim": "numeric.decrement"}
_ARRAY_UPDATE_CONNECTOR = ((0, True, 3330, "array<f64>", "result"),
                           (1, False, 4096, "i32", "index"),
                           (2, False, 135680, "array<f64>", "array"))
# Exact saved diagram bodies of the qualified NI template instances. The 2D
# instance converts flat indices to row/column coordinates with shape[1].
_ARRAY_SHUFFLES = {
    b"Shuffle 1D Array.vim": ("array<variant>", "40a25313b0e20a2e675139f848e3b1a5e888f5eb70f9b8a51a580c076b4fe7ae"),
    b"Shuffle 2D Array.vim": ("array<variant,rank=2>", "c7592f58b1b77229e6143208669d903b107cdcf11598292dda76d778d5b5efb6"),
}


@dataclass
class IndexedArrayUpdate:
    replacement: dict
    numeric_operation: str


@dataclass
class RgbToColor:
    result: dict


@dataclass
class ByteArrayChecksum:
    operation: dict
    algorithm: str


_RGB_TO_COLOR = (b"<vilib>", b"Utility", b"colorconv.llb", b"RGB to Color.vi")
_SEMAPHORE_REF = 'ref<"frog.sync.semaphore">'
_RENDEZVOUS_REF = 'ref<"frog.sync.rendezvous">'
_NATIVE_LIBRARY_CALLS = {
    (b"<vilib>", b"Utility", b"file.llb", b"Application Directory.vi"):
        ("path.application_directory", 0, 1, ((0, True, 2304, "path", "result"),)),
    (b"<vilib>", b"Utility", b"libraryn.llb", b"Generate Temporary File Path.vi"):
        ("path.generate_temporary_file", 120, 12, (
            (0, True, 3336, _ERROR_CLUSTER, "error_out"),
            (3, True, 2304, "path", "path"),
            (8, False, 2048, _ERROR_CLUSTER, "error_in"),
            (10, False, 133120, "string", "extension"))),
    (b"<vilib>", b"Utility", b"sysdir.llb", b"Get System Directory.vi"):
        ("path.get_system_directory", 120, 12, ((2, True, 2304, "path", "path"),
                                                (9, False, 2048, "bool", "create_directory"),
                                                (11, False, 4096, "i32", "directory_type"))),
    (b"<vilib>", b"Utility", b"semaphor.llb", b"Acquire Semaphore.vi"):
        ("synchronization.semaphore.acquire", 96, 8, (
            (0, True, 3332, _ERROR_CLUSTER, "error_out"),
            (1, True, 2304, "bool", "timed_out"),
            (3, True, 3335, _SEMAPHORE_REF, "semaphore_out"),
            (4, False, 2560, _ERROR_CLUSTER, "error_in"),
            (5, False, 2048, "i32", "timeout_ms"),
            (7, False, 4096, _SEMAPHORE_REF, "semaphore"))),
    (b"<vilib>", b"Utility", b"rendezvs.llb", b"Create Rendezvous.vi"):
        ("synchronization.rendezvous.create", 96, 8, (
            (0, True, 3332, _ERROR_CLUSTER, "error_out"),
            (1, True, 2304, "bool", "created_new"),
            (3, True, 2304, _RENDEZVOUS_REF, "rendezvous"),
            (4, False, 2560, _ERROR_CLUSTER, "error_in"),
            (5, False, 0, "bool", "return_existing"),
            (6, False, 2048, "i32", "size"),
            (7, False, 131072, "string", "name"))),
    (b"<vilib>", b"Utility", b"rendezvs.llb", b"Destroy Rendezvous.vi"):
        ("synchronization.rendezvous.destroy", 96, 8, (
            (0, True, 3332, _ERROR_CLUSTER, "error_out"),
            (3, True, 2304, "string", "name"),
            (4, False, 2560, _ERROR_CLUSTER, "error_in"),
            (7, False, 4096, _RENDEZVOUS_REF, "rendezvous"))),
    (b"<vilib>", b"Utility", b"rendezvs.llb", b"Get Rendezvous Status.vi"):
        ("synchronization.rendezvous.status", 120, 12, (
            (0, True, 3336, _ERROR_CLUSTER, "error_out"),
            (1, True, 2304, "i32", "size"),
            (2, True, 2304, "i32", "waiting"),
            (3, True, 3339, _RENDEZVOUS_REF, "rendezvous_out"),
            (5, True, 2304, "string", "name"),
            (8, False, 2560, _ERROR_CLUSTER, "error_in"),
            (11, False, 4096, _RENDEZVOUS_REF, "rendezvous"))),
    (b"<vilib>", b"Utility", b"semaphor.llb", b"Get Semaphore Status.vi"):
        ("synchronization.semaphore.status", 120, 12, (
            (0, True, 3336, _ERROR_CLUSTER, "error_out"),
            (1, True, 2304, "i32", "waiting_count"),
            (2, True, 2304, "i32", "available_count"),
            (3, True, 3339, _SEMAPHORE_REF, "semaphore_out"),
            (4, True, 2304, "i32", "size"),
            (5, True, 2304, "string", "name"),
            (8, False, 2560, _ERROR_CLUSTER, "error_in"),
            (11, False, 4096, _SEMAPHORE_REF, "semaphore"))),
    (b"<vilib>", b"Utility", b"rendezvs.llb", b"Not A Rendezvous.vi"):
        ("synchronization.rendezvous.not_a_rendezvous", 8, 2, (
            (0, True, 2304, "bool", "not_a_rendezvous"),
            (1, False, 4096, _RENDEZVOUS_REF, "rendezvous"))),
    (b"<vilib>", b"Utility", b"semaphor.llb", b"Not A Semaphore.vi"):
        ("synchronization.semaphore.not_a_semaphore", 8, 2, (
            (0, True, 2304, "bool", "not_a_semaphore"),
            (1, False, 4096, _SEMAPHORE_REF, "semaphore"))),
    (b"<vilib>", b"Utility", b"semaphor.llb", b"Obtain Semaphore Reference.vi"):
        ("synchronization.semaphore.obtain", 96, 8, (
            (0, True, 3332, _ERROR_CLUSTER, "error_out"),
            (1, True, 3333, "bool", "created_new"),
            (3, True, 2304, _SEMAPHORE_REF, "semaphore_out"),
            (4, False, 2560, _ERROR_CLUSTER, "error_in"),
            (5, False, 512, "bool", "create_if_not_found"),
            (6, False, 2560, "i32", "size"),
            (7, False, 68096, "string", "name"))),
    (b"<vilib>", b"Utility", b"semaphor.llb", b"Release Semaphore Reference.vi"):
        ("synchronization.semaphore.release_reference", 120, 12, (
            (0, True, 3336, _ERROR_CLUSTER, "error_out"),
            (3, True, 2304, "string", "name"),
            (8, False, 2560, _ERROR_CLUSTER, "error_in"),
            (9, False, 0, "bool", "force_destroy"),
            (11, False, 4096, _SEMAPHORE_REF, "semaphore"))),
    (b"<vilib>", b"Utility", b"semaphor.llb", b"Release Semaphore.vi"):
        ("synchronization.semaphore.release", 96, 8, (
            (0, True, 3332, _ERROR_CLUSTER, "error_out"),
            (3, True, 3335, _SEMAPHORE_REF, "semaphore_out"),
            (4, False, 2560, _ERROR_CLUSTER, "error_in"),
            (7, False, 4096, _SEMAPHORE_REF, "semaphore"))),
    (b"<vilib>", b"Utility", b"rendezvs.llb", b"Resize Rendezvous.vi"):
        ("synchronization.rendezvous.resize", 96, 8, (
            (0, True, 3332, _ERROR_CLUSTER, "error_out"),
            (2, True, 2304, "i32", "new_size"),
            (3, True, 3335, _RENDEZVOUS_REF, "rendezvous_out"),
            (4, False, 2560, _ERROR_CLUSTER, "error_in"),
            (6, False, 2048, "i32", "size_change"),
            (7, False, 4608, _RENDEZVOUS_REF, "rendezvous"))),
    (b"<vilib>", b"Utility", b"rendezvs.llb", b"Wait at Rendezvous.vi"):
        ("synchronization.rendezvous.wait", 96, 8, (
            (0, True, 3332, _ERROR_CLUSTER, "error_out"),
            (1, True, 2304, "bool", "timed_out"),
            (3, True, 3335, _RENDEZVOUS_REF, "rendezvous_out"),
            (4, False, 2560, _ERROR_CLUSTER, "error_in"),
            (5, False, 2048, "i32", "timeout_ms"),
            (7, False, 4096, _RENDEZVOUS_REF, "rendezvous"))),
    (b"<vilib>", b"Utility", b"file.llb", b"Is Path and Not Empty.vi"):
        ("path.is_not_empty", 80, 6, ((1, True, 2304, "bool", "result"), (4, False, 4096, "path", "path"))),
    (b"<vilib>", b"Utility", b"file.llb", b"Create File with Incrementing Suffix.vi"):
        ("file.create_incrementing", 120, 12, (
            (0, True, 3336, _ERROR_CLUSTER, "error_out"),
            (2, True, 3339, "path", "path_out"),
            (3, True, 2304, 'ref<"file">', "file_ref"),
            (6, False, 2048, "bool", "disable_buffering"),
            (7, False, 133120, "string", "suffix_format"),
            (8, False, 2560, _ERROR_CLUSTER, "error_in"),
            (11, False, 4608, "path", "path"))),
    (b"<vilib>", b"Utility", b"libraryn.llb", b"Compare Two Paths.vi"):
        ("path.compare", 120, 12, ((0, True, 3336, _ERROR_CLUSTER, "error_out"),
                                 (1, True, 2304, "bool", "path_2_relative_to_path_1"),
                                 (2, True, 2304, "path", "common_path"), (3, True, 2304, "path", "relative_path"),
                                 (8, False, 2560, _ERROR_CLUSTER, "error_in"),
                                 (10, False, 4096, "path", "path_2"), (11, False, 4096, "path", "path_1"))),
    (b"<vilib>", b"Utility", b"libraryn.llb", b"Get File Extension.vi"):
        ("path.get_file_extension", 120, 12, ((0, True, 3336, _ERROR_CLUSTER, "error_out"),
                                             (1, True, 2304, "string", "filename_without_extension"),
                                             (2, True, 2304, "string", "lowercase_extension"),
                                             (3, True, 3339, "path", "duplicate_file"),
                                             (4, True, 2304, "string", "unmodified_extension"),
                                             (8, False, 2048, _ERROR_CLUSTER, "error_in"), (11, False, 4096, "path", "file"))),
    (b"<vilib>", b"Utility", b"libraryn.llb", b"Recursive File List.vi"):
        ("file.labview_recursive_list", 120, 12, (
            (0, True, 3336, _ERROR_CLUSTER, "error_out"), (1, True, 2304, "i32", "count"),
            (2, True, 2304, "array<path>", "files"), (3, True, 3339, "path", "path_out"),
            (4, False, 66048, "array<string>", "exclude_folders"), (5, True, 2304, "array<path>", "folders"),
            (6, False, 0, "string", "pattern"), (8, False, 2560, _ERROR_CLUSTER, "error_in"),
            (9, False, 0, "bool", "continue_on_error"), (10, False, 2048, "bool", "include_llb"),
            (11, False, 4096, "path", "path"))),
    (b"<vilib>", b"Utility", b"libraryn.llb", b"Show in File System.vi"):
        ("file.labview_show_in_file_system", 120, 12, (
            (0, True, 3336, _ERROR_CLUSTER, "error_out"), (8, False, 2560, _ERROR_CLUSTER, "error_in"),
            (11, False, 4096, "path", "path"))),
    (b"<vilib>", b"Utility", b"colorconv.llb", b"Color to RGB.vi"):
        ("numeric.color_to_rgb", 66, 5, ((0, False, 4608, "u32", "color"),
                                       (1, True, 3328, "u32", "resolved_color"),
                                       (2, True, 2304, "u8", "red"),
                                       (3, True, 2304, "u8", "green"),
                                       (4, True, 2304, "u8", "blue"))),
    _RGB_TO_COLOR: ("numeric.data_manipulation.join_numbers", 32, 4,
                    ((0, True, 2304, "u32", "result"), (1, False, 2048, "u8", "blue"),
                     (2, False, 2048, "u8", "green"), (3, False, 2048, "u8", "red"))),
    (b"<vilib>", b"Utility", b"error.llb", b"Clear Errors.vi"):
        ("error.clear_cluster", 96, 8, ((0, True, 3332, _ERROR_CLUSTER, "error_out"),
                                       (3, True, 2304, "bool", "specific_cleared"),
                                       (4, False, 2560, _ERROR_CLUSTER, "error_in"),
                                       (7, False, 2048, "i32", "specific_code"))),
    (b"<vilib>", b"Utility", b"error.llb", b"Trim Whitespace.vi"):
        ("string.trim_whitespace", 25, 3, ((0, False, 135168, "string", "value"),
                                          (1, False, 2048, "u16", "location"),
                                          (2, True, 2304, "string", "result"))),
    (b"<vilib>", b"AdvancedString", b"Normalize End Of Line.vi"):
        ("string.normalize_end_of_line", 104, 9, ((2, True, 3335, "string", "result"),
                                                 (4, False, 0, 'enum<"line_ending",u16>', "end_of_line"),
                                                 (7, False, 4608, "string", "value"))),
}


_DATA_TYPE_LIBRARY = (b"<vilib>", b"Utility", b"Data Type")
_NATIVE_LIBRARY_CALLS[(*_DATA_TYPE_LIBRARY, b"Is or Contains Type Definition.vi")] = (
    "variant.data_type_analysis.is_or_contains_g_type", 120, 12, (
        (0, True, 3336, _ERROR_CLUSTER, "error_out"),
        (3, True, 2304, "bool", "is_or_contains_g_type"),
        (8, False, 2560, _ERROR_CLUSTER, "error_in"),
        (11, False, 4608, "variant", "variant")))
_VARIANT_INFORMATION_OUTPUTS = {
    b"Get Cluster Information.vi": ("get_cluster_info", (
        (3, "array<variant>", "cluster_elements"),)),
    b"Get Waveform Information.vi": ("get_waveform_info", (
        (3, "variant", "y_array_type"),)),
    b"Get User-Defined Refnum Information.vi": ("get_user_defined_refnum_info", (
        (1, "variant", "user_data"), (2, "string", "type_name"), (3, "string", "class_name"))),
    b"Get Fixed-Point Information.vi": ("get_fixed_point_info", (
        (1, "bool", "include_overflow_status"),
        (2, 'cluster<"Range Min":f64,"Range Max":f64,"Delta":f64>', "fxp_range"),
        (3, 'cluster<"Signed":bool,"Word Length":u32,"Integer Word Length":i32>', "fxp_representation"))),
    b"Get Type Information.vi": ("get_type_info", (
        (1, "bool", "type_definition"), (2, "string", "name"),
        (3, 'enum<"variant.analysis.data_type",u8>', "type"),
        (4, 'cluster<"Name":string,"Timestamp":u32>', "type_definition_info"))),
    b"Get Numeric Information.vi": ("get_numeric_info", (
        (1, 'enum<"variant.analysis.numeric_representation",u32>', "representation"),
        (2, 'array<cluster<"Unit Type":enum<"variant.analysis.unit_type",u16>,"Exponent":i16>>', "units"),
        (3, "array<string>", "enum_names"))),
    b"Get Array Information.vi": ("get_array_info", (
        (1, "variant", "array_element_type"),
        (2, 'array<cluster<"Type":enum<"variant.analysis.memory_type",u16>,"Size":u32>>', "array_lengths"),
        (3, "i32", "number_of_dimensions"))),
    b"Get Refnum Information.vi": ("get_refnum_info", (
        (1, 'enum<"variant.analysis.vi_server_type",u16>', "vi_server_generic_type"),
        (2, "variant", "strict_type"),
        (3, 'enum<"variant.analysis.refnum_type",u16>', "reference_type"))),
}
for _name, (_operation, _outputs) in _VARIANT_INFORMATION_OUTPUTS.items():
    _NATIVE_LIBRARY_CALLS[(*_DATA_TYPE_LIBRARY, _name)] = (
        "variant.data_type_analysis." + _operation, 120, 12, (
            (0, True, 3336, _ERROR_CLUSTER, "error_out"),
            *((slot, True, 2304, dtype, port) for slot, dtype, port in _outputs),
            (8, False, 2560, _ERROR_CLUSTER, "error_in"), (11, False, 4096, "variant", "variant")))

_LIBRARY_OPERATIONS_WITH_ERROR_SOURCE = {
    "file.create_incrementing",
    "file.labview_recursive_list", "file.labview_show_in_file_system",
    "variant.data_type_analysis.get_array_info",
    "variant.data_type_analysis.get_numeric_info",
    "variant.data_type_analysis.get_refnum_info",
    "variant.data_type_analysis.get_cluster_info", "variant.data_type_analysis.get_waveform_info",
    "variant.data_type_analysis.get_user_defined_refnum_info", "variant.data_type_analysis.get_fixed_point_info",
    "synchronization.semaphore.status", "synchronization.semaphore.release",
    "synchronization.semaphore.release_reference", "synchronization.rendezvous.status",
    "synchronization.rendezvous.resize", "synchronization.rendezvous.destroy",
}

_SPREADSHEET_LIBRARY = (b"<vilib>", b"Utility", b"file.llb")
_SPREADSHEET_BINDINGS = {
    b"Read Delimited Spreadsheet.vi": ("file.spreadsheet_read", 264, 16, (
        (0, False, 2560, "path", "path"), (1, False, 133120, "string", "format"),
        (4, True, 2304, "path", "path_out"), (5, False, 2560, "i32", "count"),
        (6, True, 2304, "array<f64,rank=2>", "data"), (7, False, 512, "i32", "offset"),
        (8, True, 2304, "array<f64>", "first_row"), (9, False, 0, "i32", "max_chars"),
        (10, True, 2304, "i32", "position"), (11, False, 2560, _ERROR_CLUSTER, "error_in"),
        (12, False, 2048, "bool", "transpose"), (13, False, 0, "string", "delimiter"),
        (14, True, 2304, "bool", "eof"), (15, True, 3339, _ERROR_CLUSTER, "error_out"))),
    b"Write Delimited Spreadsheet.vi": ("file.labview_spreadsheet_write", 264, 16, (
        (0, False, 2048, "path", "path"), (1, False, 133120, "string", "format"),
        (4, True, 2304, "path", "path_out"), (5, False, 68096, "array<f64,rank=2>", "data_2d"),
        (7, False, 133120, "array<f64>", "data_1d"), (9, False, 2048, "bool", "append"),
        (11, False, 2560, _ERROR_CLUSTER, "error_in"), (12, False, 2048, "bool", "transpose"),
        (13, False, 131072, "string", "delimiter"), (15, True, 3339, _ERROR_CLUSTER, "error_out"))),
}

_XML_FILE_LIBRARY = (b"<vilib>", b"Utility", b"xml.llb")
_XML_FILE_BINDINGS = {
    b"Read From XML File.vi": (b"Read From XML File(array).vi", ("file.labview_xml_read", 120, 12, (
        (0, True, 3336, _ERROR_CLUSTER, "error_out"), (2, True, 2304, "array<string>", "xml"),
        (3, True, 3339, "path", "path_out"), (8, False, 2560, _ERROR_CLUSTER, "error_in"),
        (11, False, 2560, "path", "path")))),
    b"Write to XML File.vi": (b"Write to XML File(string).vi", ("file.labview_xml_write", 120, 12, (
        (0, True, 3336, _ERROR_CLUSTER, "error_out"), (2, True, 3338, "string", "xml_out"),
        (3, True, 3339, "path", "path_out"), (6, False, 2560, "bool", "standalone"),
        (8, False, 2560, _ERROR_CLUSTER, "error_in"), (9, False, 68096, "string", "encoding"),
        (10, False, 68096, "string", "xml"), (11, False, 2560, "path", "path")))),
}

_CALIBRATION_LIBRARY = (b"<vilib>", b"Utility", b"TradDaqScaling.llb")
_SCALAR_CALIBRATION_BINDINGS = {
    b"Convert RTD Reading.vi": ("numeric.scaling.convert_rtd_reading", 144, 8, (
        (0, False, 2048, "f32", "voltage"), (1, False, 0, "f32", "Ro"),
        (2, False, 2048, "f32", "Iex"), (3, False, 0, "f32", "A"),
        (4, False, 0, "f32", "B"), (5, True, 2304, "f32", "temperature"))),
    b"Convert Strain Gauge Reading.vi": ("numeric.scaling.convert_strain_gauge_reading", 168, 11, (
        (0, False, 2560, "f32", "voltage"), (1, False, 0, "f32", "v"),
        (2, False, 2048, "u16", "bridge_configuration"), (3, False, 2560, "f32", "Vex"),
        (4, False, 2048, "f32", "Vinit"), (5, False, 0, "f32", "GF"),
        (6, False, 2048, "f32", "Rg"), (7, True, 2304, "f32", "strain"),
        (8, False, 0, "f32", "Rl"))),
    b"Convert Thermistor Reading.vi": ("numeric.scaling.convert_thermistor_reading", 144, 8, (
        (0, False, 2048, "f32", "voltage"), (1, False, 0, "u16", "type_of_excitation"),
        (2, False, 512, "f32", "voltage_reference"), (3, False, 512, "f32", "R1"),
        (4, False, 512, "f32", "excitation_current"), (5, True, 2304, "f32", "temperature"),
        (7, False, 0, "u16", "temperature_units"))),
    b"Convert Thermocouple Reading.vi": ("numeric.scaling.convert_thermocouple_reading", 224, 8, (
        (1, True, 2304, "f32", "temperature"), (2, False, 2048, "u16", "type_of_excitation"),
        (3, False, 2048, "u16", "temperature_units"), (4, False, 2048, "u16", "CJC_sensor"),
        (5, False, 2560, "f32", "CJC_voltage"), (6, False, 2048, "u16", "thermocouple_type"),
        (7, False, 2048, "f32", "voltage"))),
}
SGL_CALIBRATION_OPERATIONS = frozenset(binding[0] for binding in _SCALAR_CALIBRATION_BINDINGS.values())

_THERMOCOUPLE_ARRAY = b"Convert Thermocouple Reading (array).vi"
_ARRAY_THERMOCOUPLE_BINDING = ("numeric.scaling.convert_thermocouple_reading", 224, 8, (
    (1, True, 2304, "array<f32>", "temperature"), (2, False, 2048, "u16", "type_of_excitation"),
    (3, False, 2048, "u16", "temperature_units"), (4, False, 2048, "u16", "CJC_sensor"),
    (5, False, 2560, "f32", "CJC_voltage"), (6, False, 2048, "u16", "thermocouple_type"),
    (7, False, 133120, "array<f32>", "voltage")))

_WAVEFORM_CALIBRATION_CONNECTOR_FLAGS = {
    b"Convert RTD Reading.vi": {0: 2560, 5: 3328},
    b"Convert Strain Gauge Reading.vi": {0: 2560, 7: 3328},
    b"Convert Thermistor Reading.vi": {0: 2560, 5: 3328, 7: 512},
    b"Convert Thermocouple Reading.vi": {1: 3335, 7: 2560},
}


def _waveform_calibration_binding(family, binding):
    from import_labview_interfaces import F64_WAVEFORM_TYPE

    catalog, pattern, slots, schema = binding
    flags = _WAVEFORM_CALIBRATION_CONNECTOR_FLAGS[family]
    return catalog, pattern, slots, tuple(
        (slot, output, flags.get(slot, flag),
         F64_WAVEFORM_TYPE if port == "voltage" or output else dtype, port)
        for slot, output, flag, dtype, port in schema)


def _is_polymorphic_library_link(link, library, bindings):
    if link is None or link.kind != b"PUPV" or link.path_encoding != b"PTH0" or link.path_type != 0:
        return False
    path = link.path_components
    return (path[:-1] == library and path[-1] in bindings
            and link.qualified_name == path[-1:])


def is_spreadsheet_link(link):
    return _is_polymorphic_library_link(link, _SPREADSHEET_LIBRARY, _SPREADSHEET_BINDINGS)


def is_xml_file_link(link):
    return _is_polymorphic_library_link(link, _XML_FILE_LIBRARY, _XML_FILE_BINDINGS)


def is_calibration_link(link):
    return _is_polymorphic_library_link(link, _CALIBRATION_LIBRARY, _SCALAR_CALIBRATION_BINDINGS)


def _require_library_specialization(node, instance, library, concrete):
    require(instance is not None and instance.kind == b"IUVI" and instance.path_encoding == b"PTH0"
            and instance.path_type == 0 and instance.path_components == (*library, concrete)
            and instance.qualified_name == (concrete,),
            "call_specialization", "The call does not name the verified NI library instance.", f"BDHb/uid:{node.uid}")


def _spreadsheet_binding(node, call):
    name = call.dependency.path_components[-1]
    concrete = name[:-3] + b" (DBL).vi"
    _require_library_specialization(node, call.specialization, _SPREADSHEET_LIBRARY, concrete)
    return concrete, _SPREADSHEET_BINDINGS[name]


def is_random_range_link(link):
    return (link is not None and link.kind == b"PUPV" and link.path_encoding == b"PTH0" and link.path_type == 0
            and link.path_components == _RANDOM_RANGE_PATH and link.qualified_name == _RANDOM_RANGE_PATH[-1:])


def is_checksum_link(link):
    return (link is not None and link.kind == b"PUPV" and link.path_encoding == b"PTH0" and link.path_type == 0
            and link.path_components == _CHECKSUM_PATH and link.qualified_name == (_CHECKSUM_LIBRARY, _CHECKSUM_PATH[-1]))


def _byte_array_checksum(node, call, encoding, wired, connected, producers):
    selected = call.specialization
    name = selected.path_components[-1] if selected and selected.path_components else None
    require(name in _CHECKSUM_INSTANCES and selected.kind == b"IUVI" and selected.path_encoding == b"PTH0"
            and selected.path_type == 0 and selected.qualified_name == (_CHECKSUM_LIBRARY, name)
            and selected.path_components == (*_CHECKSUM_PATH[:-1], b"Instances", b"Byte Array", name),
            "call_specialization", "Unrecognized NI Byte Array Checksum specialization.", f"BDHb/uid:{node.uid}")
    algorithm = _CHECKSUM_INSTANCES[name]
    flags = 4096 if algorithm.startswith("SHA3-") else 135168
    binding = ("numeric.data_manipulation.byte_array_checksum", 120, 12, (
        (3, True, 2304, "string", "result"), (11, False, flags, "array<u8>", "array")))
    member, endpoints, defaults = _native_library_projection(
        node, call, encoding, wired, connected, producers, name, binding)
    return ByteArrayChecksum(member, algorithm), endpoints, defaults


def _random_range_binding(node, call):
    selected = call.specialization
    name = selected.path_components[-1] if selected and selected.path_components else None
    require(node.kind == "polyIUse" and is_random_range_link(call.dependency)
            and name in _RANDOM_RANGE_INSTANCES and selected.kind == b"IUVI"
            and selected.path_encoding == b"PTH0" and selected.path_type == 0
            and selected.path_components == (*_RANDOM_RANGE_PATH[:-1], name) and selected.qualified_name == (name,),
            "call_specialization", "The selected Random Number (Range) instance is unrecognized.", f"BDHb/uid:{node.uid}")
    dtype, upper_flags = _RANDOM_RANGE_INSTANCES[name]
    return name, ("numeric.random_range", 120, 12, (
        (3, True, 3338, dtype, "result"), (10, False, 2560, dtype, "lower_limit"),
        (11, False, upper_flags, dtype, "upper_limit")))


def is_native_library_dependency(link):
    path = link.path_components
    if link.kind != b"IUVI" or link.path_encoding != b"PTH0" or link.path_type != 0 or path not in _NATIVE_LIBRARY_CALLS:
        return False
    qualified = (b"NI_Data Type.lvlib", path[-1]) if path[:-1] == _DATA_TYPE_LIBRARY else path[-1:]
    return link.qualified_name == qualified


def is_embedded_instance_dependency(link):
    return (link.kind == b"IUVI" and link.path_encoding == b"PTH0" and link.path_type == 1
            and len(link.path_components) == 1 and link.qualified_name == (b"Instance", *link.path_components))


_SIMPLE_ERROR_HANDLER_PATH = (b"<vilib>", b"Utility", b"error.llb", b"Simple Error Handler.vi")


def is_simple_error_handler_link(link):
    return (link.kind == b"IUVI" and link.path_encoding == b"PTH0" and link.path_type == 0
            and link.path_components == _SIMPLE_ERROR_HANDLER_PATH
            and link.qualified_name == _SIMPLE_ERROR_HANDLER_PATH[-1:])


_SIMPLE_ERROR_HANDLER_CONNECTOR = (
    (0, True, 2304, "bool"),
    (1, True, 2304, "i32"),
    (3, False, 0, "i32"),
    (4, False, 131072, "string"),
    (5, True, 2304, "string"),
    (6, True, 3337, _ERROR_CLUSTER),
    (7, True, 2304, "string"),
    (8, False, 2048, "u16"),
    (9, False, 2560, _ERROR_CLUSTER),
)
_ERROR_FROM_CODE_PATH = (b"<vilib>", b"Utility", b"error.llb", b"Error Cluster From Error Code.vi")
_ERROR_FROM_CODE_CONNECTOR = (
    (0, True, 3334, _ERROR_CLUSTER),
    (4, False, 512, "bool"),
    (5, False, 2560, "bool"),
    (6, False, 2560, _ERROR_CLUSTER),
    (8, False, 0, "string"),
    (9, False, 4096, "i32"),
)
_INVALID_MESSAGE_FORMAT = 'The invalid message string "%s" was received in the Message Handling Loop.'


class Bundle(dict):
    """Output members plus the diagnostics for referenced VIs that could not be read."""

    def __init__(self, root):
        super().__init__()
        self.root = root
        self.unavailable = {}
        self.classes = {}
        self.members = {}
        self.class_issues = {}
        self.typedefs = {}
        self.library_documents = {}
        self.comparison_instances = {}


def resolve_bundle(source, vi, load, class_readers=None):
    """Return the original parsed VIs and their paths within the output project."""
    root_output = vi_document_path(source)
    source = Path(source).resolve()
    root = source.parent
    loaded = {source: vi}

    def load_once(path):
        if path not in loaded:
            loaded[path] = load(path)
        return loaded[path]

    bundle = Bundle(root)

    def unavailable(path, error):
        if isinstance(error, (OSError, ValueError, EOFError)) or hasattr(error, "diagnostic"):
            bundle.unavailable[path] = str(error)
            return True
        return False

    project = read_project_dependencies(source, root, load_once, on_member_error=unavailable)
    if class_readers:
        from import_labview_classes import translate_class, verify_class_typedefs
        read_bytes, load_control = class_readers
        owners = {}
        for caller, links in project.items():
            for link in links:
                if (link.target and link.status in {"local", "embedded"} and link.target.suffix.lower() == ".lvclass" and
                        link.reference.kind in {b"VIPI", b"FPPI", b"DDPI", b"VILB", b"VICC", b"TDCC"}):
                    owners.setdefault(link.target, set()).add(caller)
        for path, callers in owners.items():
            relative = path.relative_to(root).with_suffix(".fclass")
            try:
                definition, methods = translate_class(path, root, read_bytes(path), load_control, load_once)
                require(source not in methods, "class_entry", "Import this method from its enclosing project.", path.name)
                for member in methods.keys() - project.keys():
                    dependencies = read_project_dependencies(member, root, load_once)
                    require(dependencies.keys() <= project.keys() | methods.keys(), "class_method",
                            "Additional method dependencies require their own projection.", path.name)
                require(len(project.keys() | methods.keys()) <= 512, "dependency_budget",
                        "The selected project exceeds its VI dependency budget.", path.name)
            except Exception as error:
                if isinstance(error, (OSError, ValueError, EOFError)) or hasattr(error, "diagnostic"):
                    bundle.class_issues[relative.as_posix()] = str(error)
                    continue
                raise
            bundle.classes[relative] = definition
            bundle.members.update(methods)
            for member in methods:
                project.setdefault(member, ())
            for caller in callers | methods.keys():
                ids = getattr(loaded[caller], "local_class_ids", {})
                name = path.name.casefold()
                if name in ids and ids[name] != definition["id"]:
                    ids[name] = None
                else:
                    ids[name] = definition["id"]
                loaded[caller].local_class_ids = ids
        if bundle.classes:
            declarations = {path: bundle.classes[path.relative_to(root).with_suffix(".fclass")]["id"]
                            for path in owners if path.relative_to(root).with_suffix(".fclass") in bundle.classes}
            bundle.typedefs = verify_class_typedefs(project, loaded, root, declarations, read_bytes, load_control)
    destinations = set()
    for member in project:
        relative = root_output if member == source else member.relative_to(root).with_suffix(".frog")
        identity = relative.as_posix().casefold()
        require(identity not in destinations, "dependency_output_collision",
                f"Several saved dependencies map to the same output '{relative.as_posix()}'.", "LIvi")
        bundle[member] = loaded[member], relative
        destinations.add(identity)
    return bundle


def _note(resource, reason, code, **provenance):
    return {"resource": resource, "reason": reason, "code": code, **provenance}


def _source_type(datatype):
    if not datatype.complete:
        return None
    if datatype.family in TYPES:
        return TYPES[datatype.family]
    if datatype.family == "Cluster":
        fields = [_source_type(field) for field in datatype.children]
        return "cluster:" + "|".join(fields) if fields and all(fields) else None
    if datatype.family == "Array" and datatype.detail == ((255, 0xFFFFFF),):
        element = _source_type(datatype.children[0])
        if element in TYPES.values():
            return "array:" + element
    return None


def _descriptor_evidence(datatype, encoding):
    def decode(value):
        if isinstance(value, bytes):
            return value.decode(encoding, errors="backslashreplace")
        if isinstance(value, tuple):
            return [decode(item) for item in value]
        return value

    return {"kind": datatype.family, "label": decode(datatype.label),
            "definition": decode(datatype.definition), "detail": decode(datatype.detail),
            "children": [_descriptor_evidence(child, encoding) for child in datatype.children]}


def source_marker_ports(call, encoding):
    """Preserve each occupied connector slot on an untranslated ordinary call."""
    result = []
    for terminal in call.terminals:
        descriptor = terminal.datatype
        label_descriptor = descriptor
        while not label_descriptor.label and label_descriptor.family == "TypeDef" and label_descriptor.children:
            label_descriptor = label_descriptor.children[0]
        label = (label_descriptor.label.decode(encoding, errors="backslashreplace") if label_descriptor.label
                 else f"Slot {terminal.slot}")
        port = {"terminal_uid": terminal.terminal_uid, "binding_uid": terminal.binding_uid, "slot": terminal.slot,
                "label": label, "direction": "output" if terminal.output else "input",
                "source_flags": terminal.flags, "source_type": _descriptor_evidence(descriptor, encoding)}
        dtype = descriptor.native_type(encoding)
        if dtype is not None:
            port["value_type"] = dtype
        result.append(port)
    return result


def panel_terminal_type(widget):
    if widget["classId"] in {"frog.widgets.enum_control", "frog.widgets.enum_indicator"}:
        props = widget["props"]
        return f'enum<{json.dumps(props["enum.domain_id"])},{props["data_type.representation"]}>'
    return widget["valueType"]


def _native_type(widget, datatype, encoding):
    canonical = datatype.native_type(encoding)
    if canonical is None:
        return None
    while datatype.family == "TypeDef":
        datatype = datatype.children[0]
    if datatype.family == "Cluster":
        fields = sorted(widget.get("props", {}).get("cluster.elements", ()), key=lambda field: field["logical_order"])
        if len(fields) != len(datatype.children):
            return None
        ids = datatype.named_cluster_ids(encoding)
        if not ids:
            return None
        for field, child, field_id in zip(fields, datatype.children, ids):
            if field_id != field["field_id"] or _native_type(field["widget"], child, encoding) is None:
                return None
        panel_spelling = "cluster:" + "|".join(field["widget"]["valueType"] for field in fields)
        return canonical if panel_terminal_type(widget) in (canonical, panel_spelling) else None
    return canonical if panel_terminal_type(widget) in (canonical, _source_type(datatype)) else None


def connector_input_policy(binding):
    # Both saved function descriptors must agree on the wire rule.
    # Unknown and contradictory flags do not authorize an unwired call.
    if binding.connector_flags == binding.call_flags == 0:
        return "optional"
    rules = {0x0800: "recommended", 0x1000: "required"}
    rule = binding.connector_flags & 0x1800
    return rules.get(rule) if rule == (binding.call_flags & 0x1800) else None


def bind_panel(vi, widgets, evidence, *, class_method=False, read_interface=read_connector):
    """Bind complete, exactly represented native panels to their real source slots."""
    try:
        connector = read_interface(vi)
    except ProfileRefusal as error:
        issues = [_note(error.resource, str(error), error.code)]
        evidence.update(status="unavailable", diagnostics=issues)
        return issues
    evidence.update(pattern=connector.pattern, pattern_source_id=connector.source_id,
                    slots=connector.slots, bindings=[], source_connection_policy="unverified")
    # Native by-value methods accept only calls with an actual producer for each input.
    input_policy = "required" if class_method else "optional"
    widgets_by_id = {widget["id"]: widget for widget in widgets}
    required_rows = max(sum(b.output == direction for b in connector.bindings) for direction in (False, True))
    rows = {True: 0, False: 0}
    assignments = []
    result = []
    for binding in connector.bindings:
        widget_id = f"lv-widget-{binding.widget_uid}"
        widget = widgets_by_id.get(widget_id)
        location = f"FPHb/uid:{binding.widget_uid}"
        direction = "indicator" if binding.output else "control"
        dtype = _native_type(widget, binding.datatype, vi.textEncoding) if widget is not None else None
        evidence["bindings"].append({"slot": binding.slot, "widget_uid": binding.widget_uid,
                                    "direction": "output" if binding.output else "input",
                                    "source_type": binding.datatype.family,
                                    "connector_flags": binding.connector_flags, "call_flags": binding.call_flags})
        if dtype is None or widget["role"] != direction:
            result.append(_note(location, "The complete source connector slot cannot be represented by a native widget.",
                                "connector_widget", slot=binding.slot,
                                source_type=binding.datatype.family))
            continue
        row = rows[binding.output]
        zone = (_SIX_ROW_SIDES[int(binding.output)][row] if 4 < required_rows <= 6
                else row * 2 + (2 if binding.output else 1))
        slot = f"zone_{zone}"
        rows[binding.output] += 1
        port = f"slot-{binding.slot}"
        mapping = {"mode": "widget_value", "interface_map_slot": slot,
                   "connection_requirement": ("optional" if binding.output else "required" if class_method
                                              else connector_input_policy(binding) or input_policy)}
        mapping["public_output_id" if binding.output else "public_input_id"] = port
        assignments.append((widget, dtype, mapping))
    if max(rows.values()) > max(_PATTERNS_BY_ROW):
        result.append(_note("FPHb/conPane", "The source uses more positions than this FROG connector can expose.",
                            "connector_capacity"))
    if not result:
        for widget, dtype, mapping in assignments:
            if widget["valueType"] != "enum_item_id":
                widget["valueType"] = dtype
            widget["binding"] = mapping
        if assignments:
            evidence["geometry"] = "frogs_native_connector"
        if rows[False]:
            evidence["input_connection_policy"] = ", ".join(sorted({
                mapping["connection_requirement"] for _, _, mapping in assignments if "public_input_id" in mapping}))
            evidence["source_connection_policy"] = "per_slot"
    evidence.update(status="unsupported" if result else "verified", diagnostics=result)
    return result


def _ports(widgets):
    inputs = []
    outputs = []
    for widget in widgets:
        binding = widget.get("binding")
        if not binding:
            continue
        output = "public_output_id" in binding
        port = binding.get("public_output_id" if output else "public_input_id")
        if port is None:
            continue
        description = {"id": port, "source_port_id": port, "direction": "output" if output else "input",
                       "label": widget["label"] or port, "value_type": panel_terminal_type(widget),
                       "connection_requirement": binding["connection_requirement"],
                       "interface_map_slot": binding["interface_map_slot"]}
        (outputs if output else inputs).append(description)
    for values in (inputs, outputs):
        values.sort(key=lambda port: int(port["interface_map_slot"].removeprefix("zone_")))
    return inputs, outputs


def panel_interface(widgets):
    """Project native ports only from verified widget bindings."""
    inputs, outputs = _ports(widgets)
    interface = {
        "inputs": [{"id": port["id"], "label": port["label"], "type": port["value_type"],
                    "connection": port["connection_requirement"]} for port in inputs],
        "outputs": [{"id": port["id"], "label": port["label"], "type": port["value_type"]} for port in outputs],
    }
    rows = max(len(inputs), len(outputs))
    if rows:
        interface["map"] = {"binding_map_profile": "square_40x40_v1",
                            "layout_pattern_id": _PATTERNS_BY_ROW[rows], "visual_transforms": []}
    return interface


def _fallback_icon(title):
    glyph = escape(title[:2].upper() or "LV", quote=True)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40">'
            '<rect x="3" y="3" width="34" height="34" rx="4" fill="#485362" '
            'stroke="#aebdcb" stroke-width="2"/>'
            f'<text x="20" y="25" text-anchor="middle" font-size="14" fill="#fff">{glyph}</text>'
            '</svg>')


def saved_vi_icon(vi):
    """Translate the VI's fixed-size indexed artwork to self-contained SVG."""
    from pylabview.LVmisc import LABVIEW_COLOR_PALETTE_2, LABVIEW_COLOR_PALETTE_16, LABVIEW_COLOR_PALETTE_256

    invalid = []
    for ident, bits, palette in ((b"icl8", 8, LABVIEW_COLOR_PALETTE_256),
                                 (b"icl4", 4, LABVIEW_COLOR_PALETTE_16),
                                 (b"ICON", 1, LABVIEW_COLOR_PALETTE_2)):
        block = vi.blocks.get(ident)
        if block is None:
            continue
        name = ident.decode("ascii")
        if len(block.sections) != 1 or block.size != 32 * 32 * bits // 8:
            invalid.append(name)
            continue
        try:
            raw = block.getRawData(next(iter(block.sections)))
        except (EOFError, OSError, ValueError):
            invalid.append(name)
            continue
        if raw is None or len(raw) != block.size:
            invalid.append(name)
            continue
        index_mask = (1 << bits) - 1
        shifts = range(8 - bits, -1, -bits)
        pixels = [palette[(byte >> shift) & index_mask] for byte in raw for shift in shifts]
        paths = {}
        for y in range(32):
            x = 0
            for color, run in groupby(pixels[y * 32:(y + 1) * 32]):
                width = sum(1 for _ in run)
                paths.setdefault(color, []).append(f"M{x} {y}h{width}v1h-{width}z")
                x += width
        artwork = ''.join(f'<path fill="#{color:06x}" d="{"".join(runs)}"/>' for color, runs in paths.items())
        return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">' + artwork + '</svg>',
                {"status": "saved", "resource": name, "bits_per_pixel": bits, "width": 32, "height": 32,
                 "invalid_resources": invalid})
    return None, {"status": "unavailable" if invalid else "absent", "resource": None, "invalid_resources": invalid}


def member_presentation(vi, widgets, title, *, class_method=False, read_interface=read_connector):
    connector = {}
    issues = bind_panel(vi, widgets, connector, class_method=class_method, read_interface=read_interface)
    icon, source = saved_vi_icon(vi)
    return {"interface": panel_interface(widgets), "icon": {"svg": icon or _fallback_icon(title)}}, {
        "connector": connector, "icon": source}, issues


def _unwired_call_default(terminal, binding, port, widget):
    requirement = port["connection_requirement"]
    flags = (terminal.flags, binding.connector_flags, binding.call_flags)
    if requirement == "recommended":
        if all(flag in (0x0800, 0x0a00) for flag in flags):
            return True
        # LV20 also saves a recommended array with these caller and connector
        # flags. The callee's decoded control supplies the actual empty value.
        if flags != (0x10a00, 0x10a00, 0x0800) or not widget or binding.datatype.family != "Array":
            return False
        props = widget["props"]
        return (widget["classId"] == "frog.widgets.array_control" and widget["role"] == "control"
                and widget["binding"].get("public_input_id") == port["id"]
                and props.get("dimensions.rank") == 1 and props.get("dimensions.shape") == [0]
                and widget["valueType"] == port["value_type"] == f'array<{props.get("element.value_type")}>')
    if (requirement == "optional" and flags == (0, 0, 0) and binding.datatype.family == "Boolean"
            and widget and widget["valueType"] == "bool" and widget["binding"].get("public_input_id") == port["id"]):
        saved = widget.get("state", {}).get("value")
        return isinstance(saved, bool) and widget.get("props", {}).get("value") is saved
    return False


def _method_integer_default(terminal, binding, port, widget):
    # Native class calls require a producer even for NI's recommended inputs.
    if (binding.output or terminal.output or not widget or widget["role"] != "control"
            or widget["binding"].get("public_input_id") != port["id"]
            or connector_input_policy(binding) != "recommended"
            or terminal.flags != binding.connector_flags or terminal.flags != binding.call_flags):
        return None
    dtype = TYPES.get(binding.datatype.family)
    if not dtype or dtype[0] not in ("i", "u") or dtype != port["value_type"] or dtype != widget["valueType"]:
        return None
    value = widget.get("state", {}).get("value")
    configured = widget.get("props", {}).get("value")
    if type(value) is not int or type(configured) is not int or configured != value:
        return None
    bits = int(dtype[1:])
    minimum = -(1 << (bits - 1)) if dtype[0] == "i" else 0
    return (port["id"], widget["id"], dtype, value) if minimum <= value < minimum + (1 << bits) else None


def _static_call_node(node, path, title, icon, inputs, outputs):
    rows = max(len(inputs), len(outputs))
    if rows == 5:
        rows = 6
    for output, ports in ((False, inputs), (True, outputs)):
        for index, port in enumerate(ports):
            port.update(normalized_x=1.0 if output else 0.0, normalized_y=(index + 0.5) / rows)
    require(node.bounds is not None, "call_layout", "The saved call has no readable bounds.", f"BDHb/uid:{node.uid}")
    left, top, right, bottom = node.bounds
    return {"id": f"lv-call-{node.uid}", "kind": "frog_call", "type": "frog.studio.frog_call",
            "label": title, "label_visible": True,
            "layout": bounds(left, top, max(1, right - left), max(1, bottom - top)),
            "call": {"document_path": path.as_posix(), "document_title": title,
                     "icon_svg": icon, "ports": inputs + outputs}}


def _call_projection(node, call, target, source, bundle, panels, connected, read_interface, presentations):
    location = f"BDHb/uid:{node.uid}"
    if call.specialization is not None:
        require(isinstance(bundle, Bundle) and node.kind == "polyIUse" and call.dependency.kind == b"PUPV" and call.specialization.kind == b"IUVI"
                and target == resolve_local_path(call.specialization, source, bundle.root, bundle[source][0].textEncoding),
                "call_specialization", "The call does not name a verified local concrete instance.", location)
    cause = getattr(bundle, "unavailable", {}).get(target)
    if cause is not None:
        raise ProfileRefusal("call_dependency_unreadable", f"The saved call target could not be read: {cause}", location)
    require(target in bundle, "call_dependency",
            "The saved call target is outside the converted local VI bundle.", location)
    callee_vi, callee_path = bundle[target]
    pairs = match_call(call, read_interface(callee_vi), selected_variant=call.specialization is not None)
    require(target in panels, "call_panel", "The converted target has no available front panel.", location)
    inputs, outputs = _ports(panels[target])
    by_port = {port["id"]: port for port in inputs + outputs}
    expected_ports = {f"slot-{binding.slot}" for _, binding in pairs}
    require(expected_ports == by_port.keys(), "call_panel",
            "The converted target does not expose every source connector slot.", location)
    widgets = {w["id"]: w for w in panels[target]}
    method = getattr(bundle, "members", {}).get(target)
    defaults = []
    for terminal, binding in pairs:
        if not terminal.output and terminal.terminal_uid not in connected:
            port = by_port[f"slot-{binding.slot}"]
            widget = widgets.get(f"lv-widget-{binding.widget_uid}")
            saved = _method_integer_default(terminal, binding, port, widget) if method else None
            if saved is not None:
                defaults.append(saved)
                continue
            require(_unwired_call_default(terminal, binding, port, widget),
                    "call_default", f"Unwired input {port['id']} ({port['label']}) requires a verified callee default.", location)
    relative = Path(os.path.relpath(callee_path, bundle[source][1].parent))
    member = _static_call_node(node, relative, target.stem, presentations[target]["icon"]["svg"], inputs, outputs)
    endpoints = {terminal.terminal_uid: (member["id"], f"slot-{binding.slot}") for terminal, binding in pairs}
    if method:
        relative, definition = next((p, cls) for p, cls in bundle.classes.items()
                                    if cls["id"] == method["class_id"])
        member["call"]["document_path"] = ""
        member["call"]["class_operation"] = {
            "kind": "static_call", "member_id": method["method_id"],
            "class": {"id": definition["id"], "revision": definition["revision"],
                      "path": Path(os.path.relpath(relative, bundle[source][1].parent)).as_posix()},
        }
    return member, endpoints, defaults


def _enum_conversion_document(model, template, schema):
    """Specialize the type input from the saved nominal Enum, independently of its selected value."""
    from import_labview_editable import enum_literal
    from import_labview_profile import convert_constant
    from import_labview_structured import empty_array_constant, operation

    props = model["props"]
    items = props["items"]
    title = "Coerce To Type (Enum)"
    ordinal = {"classId": "frog.widgets.numeric_control", "role": "control", "valueType": "i32",
               "props": {"data_type.representation": "i32", "value": 0}, "state": {"value": 0}}
    widgets = [ordinal, deepcopy(model), deepcopy(template)]
    nodes = []
    for widget, port, label, zone, x, y in zip(widgets, ("x", "type", "result"),
            ("x", "type", "coerced x"), (1, 3, 2), (32, 32, 410), (48, 150, 64)):
        direction = "output" if port == "result" else "input"
        widget.update(id=port, label=label, bounds=bounds(x, y, 160, 36),
                      binding={"mode": "widget_value", "public_" + direction + "_id": port,
                               "interface_map_slot": f"zone_{zone}",
                               "connection_requirement": "optional" if direction == "output" else "required"})
        widget["props"]["label.visible"] = True
        nodes.append({"id": port, "kind": "widget_value", "widget": port, "label": label,
                      "type": "i32" if port == "x" else schema, "layout": bounds(x, y, 64, 28)})
    domain = empty_array_constant("domain", schema, (len(items),))
    domain.update(type="frog.studio.numeric.enum_array_constant", layout=bounds(198, 16, 100, 42),
                  array_element_template=json.dumps(template, ensure_ascii=False),
                  enum_constant=enum_literal("domain", props["enum.domain_id"], "u16",
                                             [i["text"] for i in items], 0)["enum_constant"])
    domain["array_constant"]["values"] = [str(i["numeric_value"]) for i in items]
    nodes.extend([domain, convert_constant("min", "i32", 0, 52, 228),
                  convert_constant("max", "i32", len(items) - 1, 52, 280),
                  operation("limit", "frog.studio.numeric.in_range", "numeric.in_range", layout=bounds(194, 120, 60, 54)),
                  operation("index", "frog.studio.array.index", "array.index", layout=bounds(312, 58, 64, 42))])
    # The nominal input is required on each call. The type alone determines the domain.
    edges = [{"id": f"{src}-{dst}-{dp}", "from": {"node": src, "port": sp}, "to": {"node": dst, "port": dp}}
             for src, sp, dst, dp in (("x", "value", "limit", "x"), ("lv-constant-min", "value", "limit", "lower_limit"),
                                      ("lv-constant-max", "value", "limit", "upper_limit"),
                                      ("domain", "value", "index", "array"), ("limit", "coerced", "index", "index"),
                                      ("index", "element", "result", "value"))]
    return {"format": "frog.document.draft", "draft_revision": 3, "language": "FROG", "title": title,
            "metadata": {"name": title, "description": "Convert the nonnegative I32 ordinal to the saved Enum domain."},
            "frontPanel": {"widgets": widgets}, "interface": panel_interface(widgets),
            "diagram": {"zoom_percent": 100, "nodes": nodes, "edges": edges}, "icon": {"svg": _fallback_icon(title)}}


def _project_enum_instance(graph, callee, mapping, schema, helper_path, location):
    from import_labview_editable import primitive_identity
    from import_labview_source_diagram import _i32_enum_model_wire

    loops = [n for n in graph.nodes.values() if n.kind == "forLoop"]
    primitives = [n for n in graph.nodes.values() if n.kind == "prim"]
    casts = [n for n in primitives if primitive_identity(n) == (2402, 335)]
    require(len(loops) == 1 and len(casts) == 2 and len(graph.nodes) == 7
            and sorted(map(primitive_identity, primitives)) == [(1057, 34), (1142, 56), (2402, 335), (2402, 335)]
            and not graph.issues and not mapping["detached_regions"] and len(mapping["notes"]) == 2
            and {note.get("node_uid") for note in mapping["notes"] if note.get("code") == "untranslated_operation"}
                == {n.uid for n in casts}, "embedded_instance", "Unverified Enum iteration or conversion.", location)
    widgets = callee["frontPanel"]["widgets"]
    model = next((w for w in widgets if w["role"] == "control"), {})
    array = next((w for w in widgets if w["role"] == "indicator"), {})
    template = array.get("props", {}).get("element.template", {})
    props = model.get("props", {})
    items = props.get("items", [])
    require(len(widgets) == 2 and model.get("classId") == "frog.widgets.enum_control"
            and template.get("classId") == "frog.widgets.enum_indicator" and panel_terminal_type(model) == schema
            and panel_terminal_type(template) == schema and props["data_type.representation"] == "u16"
            and items and items == template["props"].get("items")
            and [i["numeric_value"] for i in items] == list(range(len(items))),
            "embedded_instance", "The Enum model and the output array need the same ordered domain.", location)
    helper = _enum_conversion_document(model, template, schema)
    inputs, outputs = _ports(helper["frontPanel"]["widgets"])
    outer = callee["diagram"]
    loop = next(n for n in outer["nodes"] if n["id"] == f"lv-node-{loops[0].uid}")
    require(len(loop["regions"]) == 1, "embedded_instance", "Expected one For body.", location)
    diagrams = (outer, loop["regions"][0]["diagram"])
    producers = {sink: signal.source for signal in graph.signals.values() for sink in signal.targets}
    for cast in casts:
        ports = {}
        for uid in cast.terminals:
            parameter = graph.bindings[graph.terminals[uid].binding]
            index = parameter.fields.get("parmIndex")
            ports[index.value if index else 0] = uid
        require(set(ports) == {0, 1, 2} and ports[0] in producers and ports[1] in producers,
                "embedded_instance", "The Enum conversion requires wired value and model inputs.", location)
        producer = graph.bindings[graph.terminals[producers[ports[0]]].binding]
        require(_i32_enum_model_wire(cast, ports[0], producer, graph.terminals, graph.bindings),
                "embedded_instance", "Unverified I32 to nominal Enum coercion.", location)
        where = [(d, i, n) for d in diagrams for i, n in enumerate(d["nodes"]) if n["id"] == f"lv-node-{cast.uid}"]
        require(len(where) == 1, "embedded_instance", "Missing projected Enum conversion.", location)
        diagram, index, old = where[0]
        source = next((e["from"] for e in diagram["edges"]
                       if e["to"] == {"node": old["id"], "port": f"lv-port-{ports[0]}"}), {})
        if diagram is outer:
            known = any(n["id"] == source.get("node") and n.get("value_type") == "i32"
                        and n.get("text") == "2147483647" for n in diagram["nodes"])
        else:
            known = producer.kind == "lCnt" and any(e["from"] == {"node": loop["id"], "port": "iteration"}
                        and e["to"]["node"] == source.get("node") for e in diagram["edges"])
        require(known, "embedded_instance", "The Enum ordinal needs a verified nonnegative source.", location)
        call = _static_call_node(cast, helper_path, helper["title"], helper["icon"]["svg"], inputs, outputs)
        call.update(id=old["id"], layout=old["layout"])
        diagram["nodes"][index] = call
        names = {f"lv-port-{uid}": ("x", "type", "result")[slot] for slot, uid in ports.items()}
        for edge in diagram["edges"]:
            for endpoint in (edge["from"], edge["to"]):
                if endpoint["node"] == old["id"]:
                    endpoint["port"] = names[endpoint["port"]]
    return helper


def _embedded_library_projection(vi, node, call, bundle, source, wired, connected, producers):
    location = f"BDHb/uid:{call.uid}"
    name, = call.dependency.path_components
    instance = vi.load_embedded_instance(name)
    generators = [link for link in read_dependencies(instance, b"LIvi") if link.kind == b"VIVI"
                  and link.path_encoding == b"PTH0" and link.path_type == 0
                  and link.path_components[:1] == (b"<vilib>",)
                  and len(link.path_components) == 3 and link.qualified_name == link.path_components[-1:]]
    sort_2d_members = {b"Sort 2D Array.vim", b"Sort 2D Array - Pop Stack.vi", b"Sort 2D Array - Push Stack.vi"}
    if len(generators) == 3 and all(link.path_components[1] == b"Array" for link in generators) and {
        link.path_components[2] for link in generators
    } == sort_2d_members:
        generators = [link for link in generators if link.path_components[2] == b"Sort 2D Array.vim"]
    if len(generators) != 1:
        return None
    _, library, generator = generators[0].path_components
    if library == b"numeric" and generator in (b"Range Limits for Type.vim", b"Enum to Array of Enums.vim"):
        from import_labview_editable import project_editable
        from import_labview_source_diagram import decode_source_diagram

        pairs = match_call(call, read_connector(instance))
        signature = [(t.slot, t.output, t.flags, t.datatype.native_type(vi.textEncoding)) for t, _ in pairs]
        enum_array = generator == b"Enum to Array of Enums.vim"
        enum_type = signature[-1][3] if signature else None
        if enum_array:
            verified = ((call.pattern, call.slots) == (8, 2) and enum_type and enum_type.startswith('enum<')
                        and signature == [(0, True, 2304, f"array<{enum_type}>"), (1, False, 4096, enum_type)])
        else:
            verified = ((call.pattern, call.slots) == (120, 12)
                        and signature == [(2, True, 2304, "i16"), (3, True, 2304, "i16"), (11, False, 4096, "i16")])
        require(node.kind == "iUse" and verified
                and all(t.flags == port.connector_flags for t, port in pairs),
                "library_connector", "The saved numeric specialization or connector is unverified.", location)
        require(node.bounds is not None and set(node.terminals) & wired == {t.terminal_uid for t, _ in pairs}
                and all(t.terminal_uid in (producers if t.output else connected) for t, _ in pairs),
                "library_wiring", "A numeric specialization connector has no verified wire.", location)
        graph = decode_source_diagram(instance)
        require(enum_array or all(n.kind in ("sRN", "prim") for n in graph.nodes.values()),
                "embedded_instance", "The range specialization contains an unverified operation.", location)
        relative = Path("LabVIEW Library") / Path(name.decode(vi.textEncoding)).with_suffix(".frog")
        instance_source = source.parent / relative.with_suffix(".vi")
        documents, details = project_editable(instance_source, instance)
        require(len(documents) == 1 and (enum_array or details.get("execution_profile") == "labview-numeric-coercion-limits-v1"),
                "embedded_instance", "The saved numeric specialization could not be fully projected.", location)
        callee, = documents.values()
        title = generator.decode("ascii")[:-4]
        callee["metadata"].update(name=title, description=f"LabVIEW: {source.name}, VINS/{name.decode(vi.textEncoding)}; <vilib>/numeric/{title}.vim")
        destination = bundle[source][1].parent / relative
        if enum_array:
            helper_path = Path(relative.stem + "-coerce.frog")
            helper = _project_enum_instance(graph, callee, details, enum_type, helper_path, location)
            require(bundle.library_documents.setdefault(destination.parent / helper_path, helper) == helper,
                    "dependency_output_collision", "Conflicting Enum conversion models.", location)
        require(bundle.library_documents.setdefault(destination, callee) == callee, "dependency_output_collision",
                "Two different saved VI instances would share a project member.", location)
        inputs, outputs = _ports(callee["frontPanel"]["widgets"])
        obj = _static_call_node(node, relative, title, callee["icon"]["svg"], inputs, outputs)
        return obj, {t.terminal_uid: (obj["id"], f"slot-{t.slot}") for t, _ in pairs}, []
    binding = _embedded_native_binding(vi, call, instance, library, generator, location)
    if binding is None:
        return None
    member, endpoints, defaults = _native_library_projection(
        node, call, vi.textEncoding, wired, connected, producers, generator, binding)
    if generator in _ARRAY_UPDATES:
        member = IndexedArrayUpdate(member, _ARRAY_UPDATES[generator])
    return member, endpoints, defaults


def _embedded_native_binding(vi, call, instance, library, generator, location):
    if library == b"Array" and generator == b"Sort 2D Array.vim":
        diagram = instance.blocks.get(b"BDHb")
        require(diagram is not None and sha256(diagram.getData(0).read()).hexdigest() ==
                "a1c5f7843f3867e3fccd73749b0b6178a7087e563f84678f9ef48bce299bec2e",
                "library_diagram", "The saved Sort 2D diagram differs from its qualified NI template.", location)
        pairs = match_call(call, read_connector(instance))
        require(all(terminal.flags == binding.connector_flags for terminal, binding in pairs),
                "library_connector", "The saved Sort 2D instance and caller disagree on connector flags.", location)
        return "array.labview_sort_2d", 120, 12, (
            (1, True, 2304, "bool", "index_out_of_range"),
            (3, True, 3339, "array<variant,rank=2>", "result"),
            (9, False, 4096, "i32", "index"),
            (10, False, 2048, 'enum<"labview.enum.042424e77f154d6e8a146516",u16>', "dimension"),
            (11, False, 135680, "array<variant,rank=2>", "array"),
        )
    if library == b"Array" and generator == b"Remove Duplicates From 1D Array.vim":
        diagram = instance.blocks.get(b"BDHb")
        require(diagram is not None and sha256(diagram.getData(0).read()).hexdigest() ==
                "d56f686888ad70ea302b4aa7d3e7ca8a546896b55faeffecc4ac4fcade38ed18",
                "library_diagram", "The saved deduplication diagram differs from its qualified NI template.", location)
        pairs = match_call(call, read_connector(instance))
        require(all(terminal.flags == binding.connector_flags for terminal, binding in pairs),
                "library_connector", "The saved deduplication instance and caller disagree on connector flags.", location)
        return "array.labview_remove_duplicates_1d", 120, 12, (
            (3, True, 2304, "array<variant>", "result"), (11, False, 135168, "array<variant>", "array"))
    if library == b"Array" and generator in _ARRAY_SHUFFLES:
        dtype, diagram_digest = _ARRAY_SHUFFLES[generator]
        diagram = instance.blocks.get(b"BDHb")
        require(diagram is not None and sha256(diagram.getData(0).read()).hexdigest() == diagram_digest,
                "library_diagram", "The saved Shuffle Array diagram differs from its qualified NI template.", location)
        pairs = match_call(call, read_connector(instance))
        require(all(terminal.flags == binding.connector_flags for terminal, binding in pairs),
                "library_connector", "The saved Shuffle Array instance and caller disagree on connector flags.", location)
        return "array.labview_shuffle", 80, 6, ((1, True, 3332, dtype, "result"),
                                                (4, False, 135680, dtype, "array"))
    if library == b"Array" and generator in _ARRAY_UPDATES:
        pairs = match_call(call, read_connector(instance))
        require(all(terminal.flags == binding.connector_flags for terminal, binding in pairs),
                "library_connector", "The saved array instance and caller disagree on connector flags.", location)
        return "array.replace_subset", 16, 3, _ARRAY_UPDATE_CONNECTOR
    if library != b"set operations" or generator not in _SET_OPERATIONS:
        return None
    pairs = match_call(call, read_connector(instance))
    roles = ((3, True, "set"), (10, False, "set_b"), (11, False, "set_a"))
    require(len(pairs) == len(roles), "library_connector", "Unexpected Set connector arity.", location)
    set_type = pairs[0][0].datatype.native_type(vi.textEncoding)
    require(set_type and pairs[0][0].datatype.family == "Set", "library_connector",
            "The embedded Set result has no verified element type.", location)
    schema = []
    cartesian = generator == b"Set Cartesian Product.vim"
    for (terminal, binding), (slot, output, port) in zip(pairs, roles):
        actual = terminal.datatype.native_type(vi.textEncoding)
        require(terminal.slot == slot and terminal.output == output and terminal.flags == binding.connector_flags
                and terminal.datatype.family == "Set" and actual and (cartesian or actual == set_type), "library_connector",
                "The embedded Set instance requires a verified Set connector and matching types.", location)
        schema.append((slot, output, terminal.flags, actual, port))
    if cartesian:
        first, second = (pairs[i][0].datatype.value_children()[0].native_type(vi.textEncoding) for i in (2, 1))
        require(set_type == f'set<cluster<"first":{first},"second":{second}>>', "library_connector",
                "The Cartesian output must contain the elements of the first and second Sets in order.", location)
    return _SET_OPERATIONS[generator], 120, 12, schema


def _native_library_projection(node, call, encoding, wired, connected_inputs, connected_outputs, name, binding):
    catalog, pattern, slots, schema = binding
    location = f"BDHb/uid:{node.uid}"
    signature = tuple((p.slot, p.output, p.flags, p.datatype.native_type(encoding)) for p in call.terminals)
    call_kind = "polyIUse" if catalog in SGL_CALIBRATION_OPERATIONS or catalog in (
                                        "numeric.random_range", "numeric.data_manipulation.byte_array_checksum",
                                        "file.spreadsheet_read", "file.labview_spreadsheet_write",
                                        "file.labview_xml_read", "file.labview_xml_write") else "iUse"
    require(node.kind == call_kind and (call.specialization is not None) == (call_kind == "polyIUse")
            and (call.pattern, call.slots) == (pattern, slots)
            and signature == tuple(row[:4] for row in schema), "library_connector",
            "The saved library connector differs from its native equivalent.", location)
    if catalog == "string.trim_whitespace":
        selector = call.terminals[1].datatype
        require(selector.definition == (b"whitespace.ctl",) and selector.detail == (3176464700,),
                "library_connector", "The saved whitespace selector has an unverified definition.", location)
    node_id = f"lv-node-{node.uid}"
    endpoints = {}
    for port, row in zip(call.terminals, schema, strict=True):
        require(port.terminal_uid in (connected_outputs if port.output else connected_inputs),
                "library_wiring", "The saved library connector requires a verified wire on every port.", location)
        endpoints[port.terminal_uid] = (node_id, row[-1])
    require(set(node.terminals) & wired == endpoints.keys() and node.bounds is not None,
            "library_wiring", "The saved library call has an unverified endpoint or layout.", location)
    left, top, right, bottom = node.bounds
    return ({"id": node_id, "type": "frog.studio." + catalog, "kind": "primitive", "palette_catalog_id": catalog,
             "label": name.decode(encoding), "label_visible": True,
             "layout": bounds(left, top, max(1, right - left), max(1, bottom - top))},
            endpoints, [])


def _simple_error_handler_projection(node, call, encoding, wired, connected_inputs, connected_outputs):
    location = f"BDHb/uid:{node.uid}"
    layout = node.bounds
    require(layout is not None, "call_layout", "The saved call has no readable bounds.", location)
    connector = tuple((terminal.slot, terminal.output, terminal.flags, terminal.datatype.native_type(encoding))
                      for terminal in call.terminals)
    require(node.kind == "iUse" and call.specialization is None and (call.pattern, call.slots) == (161, 10)
            and connector == _SIMPLE_ERROR_HANDLER_CONNECTOR, "simple_error_handler_connector",
            "The saved Simple Error Handler connector differs from the qualified connector.", location)
    by_slot = {terminal.slot: terminal for terminal in call.terminals}
    dialog = by_slot[8].datatype
    require(dialog.family == "TypeDef" and dialog.definition == (b"DialogType.ctl",)
            and dialog.detail == (3101996562,), "simple_error_handler_connector",
            "The Simple Error Handler dialog type does not have the verified NI default.", location)
    names = {0: "error", 1: "code_out", 3: "error_code", 4: "error_source", 5: "source_out",
             6: "error_out", 7: "message", 8: "type_of_dialog", 9: "error_in"}
    attached = set(node.terminals) & wired
    bound = [terminal for terminal in call.terminals if terminal.terminal_uid in attached]
    require(attached == {terminal.terminal_uid for terminal in bound} and
            all(terminal.terminal_uid in (connected_outputs if terminal.output else connected_inputs)
                for terminal in bound), "simple_error_handler_wiring",
            "A wired Simple Error Handler terminal has no matching source or destination.", location)
    legacy = {terminal.slot for terminal in bound} == {7, 9}
    catalog = "error.simple_handler" if legacy else "error.labview_simple_handler"
    node_id = f"lv-node-{node.uid}"
    left, top, right, bottom = layout
    member = {
        "id": node_id, "kind": "primitive", "type": f"frog.studio.{catalog}",
        "palette_catalog_id": catalog, "label": "Simple Error Handler.vi", "label_visible": True,
        "documentation": {"summary": f"Saved LabVIEW library dependency: <vilib>/Utility/error.llb/Simple Error Handler.vi. Source UID {node.uid}."},
        "layout": bounds(left, top, max(1, right - left), max(1, bottom - top)),
    }
    return member, {terminal.terminal_uid: (node_id, names[terminal.slot]) for terminal in bound}, []


def invalid_message_xnode_ports(node, graph, calls, types):
    """Return the host ports only for the saved LV20 invalid-message expansion."""
    if node.kind != "xNode" or len(node.regions) != 1 or len(node.terminals) != 2 or node.frames:
        return None
    region = graph.diagrams.get(node.regions[0])
    if region is None or region.owner != node.uid or len(region.nodes) != 3 or len(region.signals) != 7:
        return None
    children = {graph.nodes[uid].kind: graph.nodes[uid] for uid in region.nodes}
    if children.keys() != {"sRN", "printf", "iUse"} or any(
            child.regions or child.frames or child.boundary_bindings for child in children.values()):
        return None
    boundary, formatter, constructor = (children[kind] for kind in ("sRN", "printf", "iUse"))

    def binding(uid):
        return graph.bindings.get(graph.terminals[uid].binding)

    host, inner = {}, {}
    boundary_bindings = set()
    for uid in node.terminals:
        terminal = graph.terminals[uid]
        connector = binding(uid)
        if connector is None or connector.kind != "xTunnel":
            return None
        name = connector.fields.get("id")
        signature = (terminal.direction, (name.payload if name else None), types(connector))
        if signature == ("sink", b"parameter 0", "string"):
            port, child_direction = "message", "source"
        elif signature == ("source", b"error out", _ERROR_CLUSTER):
            port, child_direction = "error_out", "sink"
        else:
            return None
        mates = set(connector.terminals) - {uid}
        if uid not in connector.terminals or len(mates) != 1:
            return None
        (mate,) = mates
        child_term = graph.terminals.get(mate)
        if (child_term is None or child_term.owner != boundary.uid or child_term.direction != child_direction
                or child_term.binding != connector.uid):
            return None
        boundary_bindings.add(connector.uid)
        host[port], inner[port] = uid, mate
    if host.keys() != {"message", "error_out"} or set(node.boundary_bindings) != boundary_bindings:
        return None

    call = calls.get(constructor.uid)
    if call is None or call.specialization is not None or (call.pattern, call.slots) != (208, 10):
        return None
    dependency = call.dependency
    if (dependency.kind, dependency.path_encoding, dependency.path_type, dependency.path_components,
            dependency.qualified_name) != (b"IUVI", b"PTH0", 0, _ERROR_FROM_CODE_PATH, _ERROR_FROM_CODE_PATH[-1:]):
        return None
    if tuple((port.slot, port.output, port.flags, port.datatype.native_type(types.encoding))
             for port in call.terminals) != _ERROR_FROM_CODE_CONNECTOR:
        return None
    slots = {port.slot: port.terminal_uid for port in call.terminals}
    if not set(slots.values()) <= set(constructor.terminals):
        return None

    format_ports = [binding(uid) for uid in formatter.terminals]
    if any(port is None or port.kind != "printfArg" for port in format_ports):
        return None
    if tuple((graph.terminals[uid].direction, types(port), port.flags, port.type_label)
             for uid, port in zip(formatter.terminals, format_ports, strict=True)) != (
                 ("sink", "string", 65536, None), ("source", "string", 65536, None),
                 ("source", "string", 65537, None), ("source", _ERROR_CLUSTER, 65536, "error IO"),
                 ("source", _ERROR_CLUSTER, 65537, "error IO"), ("sink", "string", None, "parameter 0")):
        return None
    format_in, _, message_out, _, _, parameter_in = formatter.terminals

    sources = {}
    for uid in region.signals:
        signal = graph.signals[uid]
        if signal.source is None or len(signal.targets) != 1:
            return None
        sources[signal.targets[0]] = signal.source
    literals = {format_in: ("string", _INVALID_MESSAGE_FORMAT), slots[4]: ("bool", False),
                slots[5]: ("bool", True), slots[9]: ("i32", 1)}
    wires = {parameter_in: inner["message"], slots[8]: message_out, inner["error_out"]: slots[0]}
    if sources.keys() != wires.keys() | literals.keys() or any(sources[target] != uid for target, uid in wires.items()):
        return None
    if set(boundary.terminals) != set(inner.values()) | {sources[target] for target in literals}:
        return None
    for target, (datatype, expected) in literals.items():
        constant = binding(sources[target])
        if constant is None or constant.kind != "bDConstDCO" or types(constant) != datatype:
            return None
        value = constant.fields.get("ConstValue")
        try:
            if not value or decode_constant_value(value.payload, datatype, f"BDHb/uid:{constant.uid}") != expected:
                return None
        except ProfileRefusal:
            return None
    return host


def is_matrix_conversion_link(link):
    return (link.kind == b"PUPV" and link.path_encoding == b"PTH0" and link.path_type == 0
            and link.path_components[:-1] == _MATRIX_DIRECTORY
            and link.path_components[-1] in _MATRIX_CONVERSIONS
            and link.qualified_name == (b"NI_Matrix.lvlib", link.path_components[-1]))


def real_matrix_port(dtype, *, typedef):
    if typedef:
        if (dtype.family != "TypeDef" or dtype.definition != (b"NI_Matrix.lvlib", b"RealMatrix.ctl")
                or dtype.detail != (0,) or len(dtype.children) != 1 or not dtype.complete):
            return False
        dtype, = dtype.children
    return (dtype.complete and dtype.family == "Array" and not dtype.definition
            and dtype.detail == ((255, 16777215),) * 2 and len(dtype.children) == 1
            and dtype.children[0].family == "NumFloat64" and dtype.children[0].complete
            and not (dtype.children[0].definition or dtype.children[0].detail or dtype.children[0].children))


def _matrix_conversion_document(title, to_matrix):
    """The real NI conversion is a typed wire. Both GS ports carry the same rank-2 DBL value."""
    widgets, nodes = [], []
    dtype = "array<f64,rank=2>"
    for slot, role in ((1, "control"), (0, "indicator")):
        label = "Real Matrix" if (slot == 0) == to_matrix else "Real 2D Array"
        name = "input" if slot else "output"
        x = 32 if slot else 272
        cell = {"id": name + "-element", "classId": "frog.widgets.numeric_" + role, "label": "",
                "valueType": "f64", "role": role, "bounds": bounds(0, 0, 64, 24),
                "props": {"data_type.representation": "f64", "label.visible": False, "value": 0}}
        widgets.append({"id": name, "classId": "frog.widgets.array_" + role, "role": role, "label": label,
                        "valueType": dtype, "bounds": bounds(x, 48, 192, 104),
                        "props": {"dimensions.rank": 2, "dimensions.shape": [0, 0], "element.value_type": "f64",
                                  "element.template": cell, "element.role": role, "element.class_id": cell["classId"],
                                  "viewport.first_indices": [0, 0], "viewport.visible_counts": [1, 1]},
                        "binding": {"mode": "widget_value", "public_" + name + "_id": f"slot-{slot}",
                                    "interface_map_slot": "zone_1" if slot else "zone_2",
                                    "connection_requirement": "required" if slot else "optional"}})
        nodes.append({"id": name + "-terminal", "kind": "widget_value", "widget": name, "type": dtype,
                      "label": label, "layout": bounds(x, 64, 64, 32)})
    edge = {"id": "value", "from": {"node": "input-terminal", "port": "value"},
            "to": {"node": "output-terminal", "port": "value"}}
    return {"format": "frog.document.draft", "draft_revision": 3, "language": "FROG", "title": title,
            "metadata": {"name": title, "description": "Real matrix conversion using a two-dimensional DBL array."},
            "frontPanel": {"widgets": widgets}, "interface": panel_interface(widgets),
            "diagram": {"zoom_percent": 100, "nodes": nodes, "edges": [edge]}, "icon": {"svg": _fallback_icon(title)}}


def _matrix_conversion(node, call, bundle, source, connected):
    location = f"BDHb/uid:{node.uid}"
    generic = call.dependency.path_components[-1]
    name = _MATRIX_CONVERSIONS[generic]
    link = call.specialization
    require(node.kind == "polyIUse" and link and link.kind == b"IUVI" and link.path_encoding == b"PTH0"
            and link.path_type == 0 and link.path_components == (*_MATRIX_DIRECTORY, name)
            and link.qualified_name == (b"NI_Matrix.lvlib", name), "call_specialization",
            "The saved matrix conversion does not select the verified real DBL instance.", location)
    to_matrix = generic == b"Array To Matrix.vi"
    require((call.pattern, call.slots) == (8, 2)
            and [(p.slot, p.output, p.flags) for p in call.terminals] == [(0, True, 3329), (1, False, 135168)]
            and all(real_matrix_port(p.datatype, typedef=p.output == to_matrix) for p in call.terminals),
            "matrix_connector", "The matrix conversion requires the verified real matrix and rank-2 DBL ports.", location)
    require(set(node.terminals) == {p.terminal_uid for p in call.terminals}
            and call.terminals[1].terminal_uid in connected, "library_wiring",
            "The real matrix conversion needs its saved input connection.", location)
    title = name.decode("ascii")[:-3]
    relative = Path("LabVIEW Library") / (title + ".frog")
    output = bundle[source][1].parent / relative
    if output not in bundle.library_documents:
        bundle.library_documents[output] = _matrix_conversion_document(title, to_matrix)
    callee = bundle.library_documents[output]
    inputs, outputs = _ports(callee["frontPanel"]["widgets"])
    obj = _static_call_node(node, relative, title, callee["icon"]["svg"], inputs, outputs)
    return obj, {p.terminal_uid: (obj["id"], f"slot-{p.slot}") for p in call.terminals}, []


def _regex_xnode_projections(dependencies, graph, types):
    """Bind the saved NI RegExp xNode through its resource link and typed host terminals."""
    name = b"Match Regular Expression.xnode"
    schema = {
        "input string": ("value", "sink", "string"),
        "regular expression": ("regular_expression", "sink", "string"),
        "ignore case? (F)": ("ignore_case", "sink", "bool"),
        "multiline? (F)": ("multiline", "sink", "bool"),
        "offset (0)": ("offset", "sink", "i32"),
        "error in": ("error_in", "sink", _ERROR_CLUSTER),
        "before match": ("before_match", "source", "string"),
        "whole match": ("whole_match", "source", "string"),
        "after match": ("after_match", "source", "string"),
        "offset past match": ("offset_past_match", "source", "i32"),
        "error out": ("error_out", "source", _ERROR_CLUSTER),
    }
    result = {}
    for link in dependencies:
        if (link.kind, link.path_encoding, link.path_type, link.qualified_name,
                link.path_components) != (b"XNXI", b"PTH0", 0, (name,), (b"<vilib>", b"regexp", name)):
            continue
        for uid in link.diagram_offsets:
            node = graph.nodes.get(uid)
            if node is None or node.kind != "xNode" or len(node.terminals) != len(schema):
                continue
            node_id = f"lv-node-{uid}"
            ports = {}
            for terminal_id in node.terminals:
                terminal = graph.terminals[terminal_id]
                binding = graph.bindings.get(terminal.binding)
                if binding is None or binding.kind != "xTunnel" or binding.owner != uid:
                    break
                signature = schema.get(binding.type_label)
                if signature is None or signature[1:] != (terminal.direction, types(binding)):
                    break
                ports[terminal_id] = (node_id, signature[0])
            if len(set(ports.values())) == len(schema):
                catalog = "string.match_regular_expression"
                member = {"id": node_id, "kind": "primitive", "type": "frog.studio." + catalog,
                          "palette_catalog_id": catalog, "label": "Match Regular Expression", "label_visible": True}
                result[uid] = (member, ports, [], [])
    return result


def project_calls(vi, graph, source, bundle, panels, presentations, read_interface, types=None):
    """Project only verified native calls and return local notes for preserved source markers."""
    nodes = {node.uid: node for node in graph.nodes.values() if node.kind in _CALL_CLASSES}
    has_xnodes = types is not None and any(node.kind == "xNode" for node in graph.nodes.values())
    if not nodes and not has_xnodes:
        return {}
    source = Path(source).resolve()
    root = bundle.root
    try:
        dependencies = read_dependencies(vi, b"LIbd")
    except ProfileRefusal as error:
        return {uid: (None, {}, [_note(error.resource, str(error), error.code, uid=uid)], []) for uid in nodes}
    try:
        calls = read_call_links(vi, dependencies)
        call_error = None
    except ProfileRefusal as error:
        calls, call_error = {}, error

    poly_error = None
    poly_issues = {}
    if any(node.kind == "polyIUse" for node in nodes.values()):
        try:
            calls.update(read_call_links(vi, dependencies, polymorphic=True, occurrence_errors=poly_issues))
        except ProfileRefusal as error:
            poly_error = error
    connected = {uid for signal in graph.signals.values() if signal.source is not None for uid in signal.targets}
    wired = {uid for signal in graph.signals.values() for uid in signal.endpoints}
    producers = {signal.source for signal in graph.signals.values() if signal.source is not None and signal.targets}
    linked_nodes = {}
    for dependency in dependencies:
        if dependency.kind in {b"IUVI", b"PUPV"}:
            for uid in dependency.diagram_offsets:
                if dependency.kind == b"PUPV" or uid not in linked_nodes:
                    linked_nodes[uid] = dependency
    result = _regex_xnode_projections(dependencies, graph, types) if has_xnodes else {}
    for uid, node in nodes.items():
        location = f"BDHb/uid:{uid}"
        call = calls.get(uid)
        dependency = (call.specialization or call.dependency) if call is not None else linked_nodes.get(uid)
        provenance = {"uid": uid}
        try:
            target = None
            if dependency:
                name = "::".join(part.decode(vi.textEncoding, errors="backslashreplace")
                                 for part in dependency.qualified_name)
                if name:
                    provenance["target"] = name
                if (dependency.path_encoding == b"PTH0" and dependency.path_type == 0
                        and dependency.path_components[:1] == (b"<vilib>",)):
                    provenance["library_target"] = "/".join(
                        part.decode(vi.textEncoding, errors="backslashreplace") for part in dependency.path_components)
                target = resolve_local_path(dependency, source, root, vi.textEncoding)
                if target in bundle:
                    provenance["member"] = bundle[target][1].as_posix()
            error = poly_issues.get(uid, poly_error) if node.kind == "polyIUse" else call_error
            if error is not None:
                raise error
            require(call is not None, "call_specialization",
                    "This saved call is not an ordinary VI connector binding.", location)
            if is_simple_error_handler_link(dependency):
                member, endpoints, defaults = _simple_error_handler_projection(
                    node, call, vi.textEncoding, wired, connected, producers)
            elif is_random_range_link(call.dependency) and target not in bundle:
                name, binding = _random_range_binding(node, call)
                member, endpoints, defaults = _native_library_projection(
                    node, call, vi.textEncoding, wired, connected, producers, name, binding)
            elif is_matrix_conversion_link(call.dependency) and target not in bundle:
                member, endpoints, defaults = _matrix_conversion(node, call, bundle, source, connected)
            elif is_checksum_link(call.dependency) and target not in bundle:
                member, endpoints, defaults = _byte_array_checksum(node, call, vi.textEncoding, wired, connected, producers)
            elif is_spreadsheet_link(call.dependency) and target not in bundle:
                name, binding = _spreadsheet_binding(node, call)
                member, endpoints, defaults = _native_library_projection(
                    node, call, vi.textEncoding, wired, connected, producers, name, binding)
                member["labview_resource_error_call_chain"] = ""
            elif is_xml_file_link(call.dependency) and target not in bundle:
                version = vi.getFileVersion()
                require(version["major"] == 20 and version["minor"] == 0, "library_version",
                        "The saved XML file connector belongs to an unverified LabVIEW library version.", location)
                name, binding = _XML_FILE_BINDINGS[call.dependency.path_components[-1]]
                _require_library_specialization(node, call.specialization, _XML_FILE_LIBRARY, name)
                member, endpoints, defaults = _native_library_projection(
                    node, call, vi.textEncoding, wired, connected, producers, name, binding)
            elif is_calibration_link(call.dependency) and target not in bundle:
                family = call.dependency.path_components[-1]
                name = family[:-3] + b" (scaler).vi"
                binding = _SCALAR_CALIBRATION_BINDINGS[family]
                waveform = family[:-3] + b" (waveform).vi"
                selected = call.specialization.path_components[-1:] if call.specialization else ()
                if selected == (waveform,):
                    name, binding = waveform, _waveform_calibration_binding(family, binding)
                elif family == b"Convert Thermocouple Reading.vi" and selected == (_THERMOCOUPLE_ARRAY,):
                    name, binding = _THERMOCOUPLE_ARRAY, _ARRAY_THERMOCOUPLE_BINDING
                _require_library_specialization(node, call.specialization, _CALIBRATION_LIBRARY, name)
                member, endpoints, defaults = _native_library_projection(
                    node, call, vi.textEncoding, wired, connected, producers, name, binding)
            elif call.specialization is None and is_native_library_dependency(call.dependency):
                path = call.dependency.path_components
                member, endpoints, defaults = _native_library_projection(
                    node, call, vi.textEncoding, wired, connected, producers, path[-1], _NATIVE_LIBRARY_CALLS[path])
                if path == _RGB_TO_COLOR:
                    member = RgbToColor(member)
                elif member["palette_catalog_id"] in _LIBRARY_OPERATIONS_WITH_ERROR_SOURCE:
                    member["labview_resource_error_call_chain"] = ""
            elif comparison := bundle.comparison_instances.get((source, uid)):
                from import_labview_comparisons import project_comparison_call
                relative, callee, member, endpoints = project_comparison_call(
                    *comparison, source, node, call, wired, connected, producers)
                destination = bundle[source][1].parent / relative
                require(bundle.library_documents.setdefault(destination, callee) == callee,
                        "dependency_output_collision", "Two comparisons would share a generated member.", location)
                defaults = []
            elif (call.specialization is None and is_embedded_instance_dependency(call.dependency)
                  and hasattr(vi, "load_embedded_instance") and (resolved := _embedded_library_projection(
                      vi, node, call, bundle, source, wired, connected, producers))):
                member, endpoints, defaults = resolved
            else:
                member, endpoints, defaults = _call_projection(node, call, target, source, bundle, panels, connected,
                                                               read_interface, presentations)
            result[uid] = (member, endpoints, [], defaults)
        except ProfileRefusal as error:
            if call is not None:
                provenance["ports"] = source_marker_ports(call, vi.textEncoding)
            result[uid] = (None, {}, [_note(error.resource, str(error), error.code, **provenance)], [])
    if types is not None and call_error is None and vi.getFileVersion()["major"] == 20:
        for node in graph.nodes.values():
            ports = invalid_message_xnode_ports(node, graph, calls, types)
            if ports is None:
                continue
            node_id = f"lv-node-{node.uid}"
            obj = {"id": node_id, "kind": "primitive", "type": "frog.studio.error.invalid_message",
                   "palette_catalog_id": "error.invalid_message", "label": "Invalid Message", "label_visible": True,
                   "documentation": {"summary": f"LabVIEW invalid-message xNode, source UID {node.uid}, saved diagram {node.regions[0]}."}}
            result[node.uid] = (obj, {uid: (node_id, port) for port, uid in ports.items()}, [], [])
    return result
