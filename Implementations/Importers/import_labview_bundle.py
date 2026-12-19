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


_CALIBRATION_INSTANCES = {
    family[:-3] + suffix: family
    for family in _SCALAR_CALIBRATION_BINDINGS
    for suffix in (b" (scaler).vi", b" (waveform).vi")
}
_CALIBRATION_INSTANCES[_THERMOCOUPLE_ARRAY] = b"Convert Thermocouple Reading.vi"


def _calibration_instance(link):
    if link is None or link.kind != b"IUVI" or link.path_encoding != b"PTH0" or link.path_type != 0:
        return False
    path = link.path_components
    return (path[:-1] == _CALIBRATION_LIBRARY and path[-1] in _CALIBRATION_INSTANCES
            and link.qualified_name == path[-1:])


def is_calibration_link(link):
    return _calibration_instance(link) or _is_polymorphic_library_link(
        link, _CALIBRATION_LIBRARY, _SCALAR_CALIBRATION_BINDINGS)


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


# The direct DBL member in LV20 has different upper-bound flags from
# the selected polymorphic DBL member. Admit only observed direct forms.
_RANDOM_RANGE_DIRECT_UPPER = {
    b"Random Number (Range) DBL.vi": 2048,
    b"Random Number (Range) I64.vi": 2560,
}


def _random_range_instance(link):
    if (link is None or link.kind != b"IUVI" or link.path_encoding != b"PTH0" or link.path_type != 0
            or not link.path_components):
        return None
    name = link.path_components[-1]
    if (name in _RANDOM_RANGE_INSTANCES and link.path_components == (*_RANDOM_RANGE_PATH[:-1], name)
            and link.qualified_name == (name,)):
        return name
    return None


def is_random_range_link(link):
    if _random_range_instance(link) in _RANDOM_RANGE_DIRECT_UPPER:
        return True
    return (link is not None and link.kind == b"PUPV" and link.path_encoding == b"PTH0" and link.path_type == 0
            and link.path_components == _RANDOM_RANGE_PATH and link.qualified_name == _RANDOM_RANGE_PATH[-1:])


def _checksum_instance(link):
    if link is None or link.kind != b"IUVI" or link.path_encoding != b"PTH0" or link.path_type != 0:
        return False
    name = link.path_components[-1] if link.path_components else None
    return (name in _CHECKSUM_INSTANCES and link.qualified_name == (_CHECKSUM_LIBRARY, name)
            and link.path_components == (*_CHECKSUM_PATH[:-1], b"Instances", b"Byte Array", name))


def is_checksum_link(link):
    return _checksum_instance(link) or (
        link is not None and link.kind == b"PUPV" and link.path_encoding == b"PTH0" and link.path_type == 0
        and link.path_components == _CHECKSUM_PATH and link.qualified_name == (_CHECKSUM_LIBRARY, _CHECKSUM_PATH[-1]))


def _byte_array_checksum(node, call, encoding, wired, connected, producers):
    # A direct iUse and the resolved member of a polyIUse share the same strict NI identity.
    selected = call.specialization if call.dependency.kind == b"PUPV" else call.dependency
    require(is_checksum_link(call.dependency) and _checksum_instance(selected),
            "call_specialization", "Unrecognized NI Byte Array Checksum specialization.", f"BDHb/uid:{node.uid}")
    name = selected.path_components[-1]
    algorithm = _CHECKSUM_INSTANCES[name]
    flags = 4096 if algorithm.startswith("SHA3-") else 135168
    binding = ("numeric.data_manipulation.byte_array_checksum", 120, 12, (
        (3, True, 2304, "string", "result"), (11, False, flags, "array<u8>", "array")))
    member, endpoints, defaults = _native_library_projection(
        node, call, encoding, wired, connected, producers, name, binding)
    return ByteArrayChecksum(member, algorithm), endpoints, defaults


def _random_range_binding(node, call):
    direct = node.kind == "iUse" and call.specialization is None
    selected = call.dependency if direct else call.specialization
    name = _random_range_instance(selected)
    require(is_random_range_link(call.dependency) and name is not None
            and ((direct and name in _RANDOM_RANGE_DIRECT_UPPER)
                 or (node.kind == "polyIUse" and call.dependency.kind == b"PUPV")),
            "call_specialization", "The selected Random Number (Range) instance is unrecognized.", f"BDHb/uid:{node.uid}")
    dtype, upper_flags = _RANDOM_RANGE_INSTANCES[name]
    if direct:
        upper_flags = _RANDOM_RANGE_DIRECT_UPPER[name]
    return name, ("numeric.random_range", 120, 12, (
        (3, True, 3338, dtype, "result"), (10, False, 2560, dtype, "lower_limit"),
        (11, False, upper_flags, dtype, "upper_limit")))


# Saved NI Math library identities. Each schema lists (connector slot, output,
# flags, native type, GS port). Paths are relative to the NI vi.lib root.
_CONTOUR_LINE = 'cluster<"height":f64,"Contour Segments":array<cluster<"X":array<f64>,"Y":array<f64>,"closed?":bool>>>'
_CONTOUR_GRAPH = 'cluster<"element1":array<f64>,"element2":array<f64>>'


def _contour_binding(mode):
    scalar = mode == "single"
    def result(t):
        return t if scalar else f"array<{t}>"
    selector = {"single": (8, False, 2048, "f64", "level"),
                "multiple": (8, False, 133632, "array<f64>", "levels"),
                "automatic": (6, False, 2560, "i32", "count")}[mode]
    return ("math.geometry.contour_line", 120, 12, (
        (0, True, 2304, "i32", "error"),
        (2, True, 2304, result(_CONTOUR_LINE), "line"),
        (3, True, 2304, result(_CONTOUR_GRAPH), "graph"),
        selector,
        (9, False, 135168 if scalar else 4096, "array<f64,rank=2>", "z"),
        (10, False, 68096, "array<f64>", "y_axis"),
        (11, False, 68096, "array<f64>", "x_axis"),
    ))


_MATH_BINDINGS = {
    (b'NI_Gmath.lvlib', b'gmath', b'parser.llb'): {
        (b'Eval Parsed Formula Node.vi', None): (
            "math.formula.eval_node_table", 56, 5, (
                (0, True, 3330, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
                (1, True, 2304, 'array<f64>', 'result'),
                (2, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
                (3, False, 2048, 'cluster<"Y Values":array<f64,rank=2>,"Tables":array<i32,rank=3>,"Variables input decode":array<i32>,"Variables output decode":array<i32>>', 'parsed_formula'),
                (4, False, 68096, 'array<f64>', 'input_values'),
            )),
        (b'Parse Formula Node.vi', None): (
            "math.formula.parse_node_table", 72, 6, (
                (0, True, 3330, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
                (1, True, 2304, 'cluster<"Y Values":array<f64,rank=2>,"Tables":array<i32,rank=3>,"Variables input decode":array<i32>,"Variables output decode":array<i32>>', 'parsed_formula'),
                (2, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
                (3, False, 133120, 'string', 'formula'),
                (4, False, 133120, 'array<string>', 'variables_output'),
                (5, False, 133120, 'array<string>', 'variables_input'),
            )),
        (b'Eval Parsed Formula String.vi', None): (
            "math.formula.eval_table", 72, 6, (
                (0, True, 3330, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
                (1, True, 2304, 'f64', 'result'),
                (2, False, 2048, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
                (3, False, 2560, 'cluster<"Table":array<i32,rank=2>,"Y Values":array<f64>>', 'parsed_formula'),
                (4, False, 133120, 'array<string>', 'variables'),
                (5, False, 68096, 'array<f64>', 'x_values'),
            )),
        (b'Parse Formula String.vi', None): (
            "math.formula.parse_table", 40, 4, (
                (0, True, 3330, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
                (1, True, 2304, 'cluster<"Table":array<i32,rank=2>,"Y Values":array<f64>>', 'parsed_formula'),
                (2, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
                (3, False, 68096, 'string', 'formula'),
            )),
        (b'Substitute Variables.vi', None): (
            "math.formula.substitute_variables", 56, 5, (
                (0, True, 3330, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
                (1, True, 2304, 'string', 'substituted'),
                (2, False, 2048, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
                (3, False, 133120, 'array<cluster<"parameter name":string,"parameter content":string>>', 'rules'),
                (4, False, 68096, 'string', 'formula'),
            )),
        (b'Eval Formula Node.vi', None): (
            "math.formula.node", 136, 7, (
                (0, False, 133120, 'array<string>', 'input_variables'),
                (1, False, 68096, 'array<f64>', 'input_values'),
                (2, False, 133120, 'array<string>', 'output_variables'),
                (3, False, 133120, 'string', 'formula'),
                (4, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
                (5, True, 2304, 'array<f64>', 'output_values'),
                (6, True, 3332, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
            )),
        (b'Eval Formula String.vi', None): (
            "math.formula.eval_string", 40, 4, (
                (0, True, 3330, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
                (1, True, 2304, 'f64', 'result'),
                (2, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
                (3, False, 68096, 'string', 'formula'),
            )),
        (b'Eval Multi-Variable Array.vi', None): (
            "math.formula.multi_array", 72, 6, (
                (0, True, 3330, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
                (1, True, 2304, 'array<f64>', 'y_values'),
                (2, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
                (3, False, 133120, 'array<string>', 'variables'),
                (4, False, 133120, 'array<f64,rank=2>', 'x_values'),
                (5, False, 68096, 'string', 'formula'),
            )),
        (b'Eval Multi-Variable Scalar.vi', None): (
            "math.formula.multi_scalar", 72, 6, (
                (0, True, 3330, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
                (1, True, 2304, 'f64', 'result'),
                (2, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
                (3, False, 133120, 'array<string>', 'variables'),
                (4, False, 133120, 'array<f64>', 'x_values'),
                (5, False, 68096, 'string', 'formula'),
            )),
        (b'Eval Single-Variable Array.vi', None): (
            "math.formula.single_array", 56, 5, (
                (0, True, 3330, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
                (1, True, 2304, 'array<f64>', 'y_values'),
                (2, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
                (3, False, 133120, 'array<f64>', 'x_values'),
                (4, False, 68096, 'string', 'formula'),
            )),
        (b'Eval Single-Variable Scalar.vi', None): (
            "math.formula.single_scalar", 56, 5, (
                (0, True, 3330, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
                (1, True, 2304, 'f64', 'result'),
                (2, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
                (3, False, 2048, 'f64', 'x'),
                (4, False, 68096, 'string', 'formula'),
            )),
    },
    (b'NI_AALBLAS.lvlib', b'Analysis', b'BLAS.llb'): {
        (b'amax - Max Element Index.vi', b'idamax - Max Element Index (DBL).vi'): (
            "math.linear_algebra.blas.iamax", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'i32', 'result'),
                (7, False, 2048, 'i32', 'x_inc'),
                (11, False, 2048, 'array<f64>', 'x'),
            )),
        (b'amin - Min Element Index.vi', b'idamin - Min Element Index (DBL).vi'): (
            "math.linear_algebra.blas.iamin", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'i32', 'result'),
                (7, False, 2048, 'i32', 'x_inc'),
                (11, False, 2048, 'array<f64>', 'x'),
            )),
        (b'asum - Absolute Values Sum.vi', b'dasum - Absolute Values Sum (DBL).vi'): (
            "math.linear_algebra.blas.asum", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'f64', 'result'),
                (7, False, 2048, 'i32', 'x_inc'),
                (11, False, 2048, 'array<f64>', 'x'),
            )),
        (b'axpy - Scalar-Vector Product.vi', b'daxpy - Scalar-Vector Product (DBL).vi'): (
            "math.linear_algebra.blas.axpy", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 3338, 'array<f64>', 'result'),
                (5, False, 2048, 'i32', 'y_inc'),
                (6, False, 2048, 'f64', 'alpha'),
                (7, False, 2048, 'i32', 'x_inc'),
                (10, False, 68096, 'array<f64>', 'y'),
                (11, False, 2048, 'array<f64>', 'x'),
            )),
        (b'copy - Vector Copy.vi', b'dcopy - Vector Copy (DBL).vi'): (
            "math.linear_algebra.blas.copy", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 3338, 'array<f64>', 'result'),
                (5, False, 2048, 'i32', 'y_inc'),
                (7, False, 2048, 'i32', 'x_inc'),
                (10, False, 68096, 'array<f64>', 'y'),
                (11, False, 2048, 'array<f64>', 'x'),
            )),
        (b'ddot - Dot Product (DBL).vi', None): (
            "math.linear_algebra.blas.ddot", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'f64', 'result'),
                (5, False, 2048, 'i32', 'y_inc'),
                (7, False, 2048, 'i32', 'x_inc'),
                (10, False, 2048, 'array<f64>', 'y'),
                (11, False, 2048, 'array<f64>', 'x'),
            )),
        (b'dger - General Matrix Rank-1 Update (DBL).vi', None): (
            "math.linear_algebra.blas.dger", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 3337, 'array<f64,rank=2>', 'result'),
                (6, False, 2048, 'f64', 'alpha'),
                (9, False, 68096, 'array<f64,rank=2>', 'a'),
                (10, False, 2048, 'array<f64>', 'y'),
                (11, False, 2048, 'array<f64>', 'x'),
            )),
        (b'nrm2 - Vector 2-Norm.vi', b'dnrm2 - Vector 2-Norm (DBL).vi'): (
            "math.linear_algebra.blas.nrm2", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'f64', 'result'),
                (7, False, 2048, 'i32', 'x_inc'),
                (11, False, 2048, 'array<f64>', 'x'),
            )),
        (b'rot - Givens Rotation.vi', b'drot - Givens Rotation (DBL).vi'): (
            "math.linear_algebra.blas.rot", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 3338, 'array<f64>', 'y_out'),
                (3, True, 3339, 'array<f64>', 'x_out'),
                (5, False, 2048, 'i32', 'y_inc'),
                (7, False, 2048, 'i32', 'x_inc'),
                (8, False, 2048, 'f64', 's'),
                (9, False, 2048, 'f64', 'c'),
                (10, False, 68096, 'array<f64>', 'y'),
                (11, False, 68096, 'array<f64>', 'x'),
            )),
        (b'rotg - Givens Rotation Parameters.vi', b'drotg - Givens Rotation Parameters (DBL).vi'): (
            "math.linear_algebra.blas.rotg", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'f64', 's'),
                (3, True, 2304, 'f64', 'c'),
                (4, True, 3338, 'f64', 'z'),
                (5, True, 3339, 'f64', 'r'),
                (10, False, 4608, 'f64', 'y'),
                (11, False, 4608, 'f64', 'x'),
            )),
        (b'swap - Vector Swap.vi', b'dswap - Vector Swap (DBL).vi'): (
            "math.linear_algebra.blas.swap", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 3338, 'array<f64>', 'y_out'),
                (3, True, 3339, 'array<f64>', 'x_out'),
                (5, False, 2048, 'i32', 'y_inc'),
                (7, False, 2048, 'i32', 'x_inc'),
                (10, False, 68096, 'array<f64>', 'y'),
                (11, False, 68096, 'array<f64>', 'x'),
            )),
        (b'zdotc - Dot Product with Conjugation (CDB).vi', None): (
            "math.linear_algebra.blas.zdotc", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'c64', 'result'),
                (5, False, 2048, 'i32', 'y_inc'),
                (7, False, 2048, 'i32', 'x_inc'),
                (10, False, 2048, 'array<c64>', 'y'),
                (11, False, 2048, 'array<c64>', 'x'),
            )),
        (b'zdotu - Dot Product (CDB).vi', None): (
            "math.linear_algebra.blas.zdotu", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'c64', 'result'),
                (5, False, 2048, 'i32', 'y_inc'),
                (7, False, 2048, 'i32', 'x_inc'),
                (10, False, 2048, 'array<c64>', 'y'),
                (11, False, 2048, 'array<c64>', 'x'),
            )),
    },
    (b'NI_AALBase.lvlib', b'Analysis', b'7linalg.llb'): {
        (b'Matrix Exp.vi', b'Real Matrix Exp.vi'): (
            "math.linear_algebra.matrix_exp", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 3331, 'array<f64,rank=2>', 'result'),
                (3, False, 2560, 'array<f64,rank=2>', 'a'),
            )),
        (b'Matrix Power.vi', b'Real Matrix Power.vi'): (
            "math.linear_algebra.matrix_power", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 3331, 'array<f64,rank=2>', 'result'),
                (2, False, 2048, 'i32', 'n'),
                (3, False, 2560, 'array<f64,rank=2>', 'a'),
            )),
        (b'Real Matrix Exp.vi', None): (
            "math.linear_algebra.matrix_exp", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 3331, 'array<f64,rank=2>', 'result'),
                (3, False, 2560, 'array<f64,rank=2>', 'a'),
            )),
        (b'Real Matrix Power.vi', None): (
            "math.linear_algebra.matrix_power", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 3331, 'array<f64,rank=2>', 'result'),
                (2, False, 2048, 'i32', 'n'),
                (3, False, 2560, 'array<f64,rank=2>', 'a'),
            )),
    },
    (b'NI_AALBase.lvlib', b'Analysis', b'baseanly.llb'): {
        (b'Histogram.vi', None): ("math.statistics.histogram", 120, 12, (
            (0, True, 2304, "i32", "error"),
            (1, True, 2304, "array<f64>", "centers"),
            (2, True, 2304, "array<i32>", "counts"),
            (3, True, 2304, 'cluster<"X Values":array<f64>,"Histogram: h(x)":array<i32>>', "graph"),
            (10, False, 2560, "i32", "intervals"),
            (11, False, 2048, "array<f64>", "x"),
        )),
        (b'Dot Product.vi', b'Real Dot Product.vi'): (
            "math.linear_algebra.dot_product", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'result'),
                (2, False, 2048, 'array<f64>', 'y'),
                (3, False, 2048, 'array<f64>', 'x'),
            )),
        (b'Mean.vi', b'Mean (DBL).vi'): (
            "math.statistics.mean", 18, 3, (
                (0, False, 2048, 'array<f64>', 'x'),
                (1, True, 2304, 'f64', 'mean'),
                (2, True, 2304, 'i32', 'error'),
            )),
        (b'Median.vi', None): (
            "math.statistics.median", 18, 3, (
                (0, False, 2048, 'array<f64>', 'x'),
                (1, True, 2304, 'f64', 'median'),
                (2, True, 2304, 'i32', 'error'),
            )),
        (b'Mode.vi', b'Unimode.vi'): (
            "math.statistics.mode", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'mode'),
                (2, False, 2048, 'i32', 'intervals'),
                (3, False, 2048, 'array<f64>', 'x'),
            )),
        (b'Outer Product.vi', b'Real Outer Product.vi'): (
            "math.linear_algebra.outer_product", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'array<f64,rank=2>', 'result'),
                (2, False, 2048, 'array<f64>', 'y'),
                (3, False, 2048, 'array<f64>', 'x'),
            )),
        (b'Real Dot Product.vi', None): (
            "math.linear_algebra.dot_product", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'result'),
                (2, False, 2048, 'array<f64>', 'y'),
                (3, False, 2048, 'array<f64>', 'x'),
            )),
        (b'Real Outer Product.vi', None): (
            "math.linear_algebra.outer_product", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'array<f64,rank=2>', 'result'),
                (2, False, 2048, 'array<f64>', 'y'),
                (3, False, 2048, 'array<f64>', 'x'),
            )),
        (b'Unimode.vi', None): (
            "math.statistics.mode", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'mode'),
                (2, False, 2048, 'i32', 'intervals'),
                (3, False, 2048, 'array<f64>', 'x'),
            )),
    },
    (b'NI_AALPro.lvlib', b'Analysis', b'2dsp.llb'): {
        (b'Integral x(t).vi', None): (
            "math.calculus.integral_xt", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 3339, 'array<f64>', 'integral_x'),
                (6, False, 2048, 'i32', 'integration_method'),
                (8, False, 2048, 'f64', 'dt'),
                (9, False, 2048, 'array<f64>', 'final_condition'),
                (10, False, 2048, 'array<f64>', 'initial_condition'),
                (11, False, 68096, 'array<f64>', 'x'),
            )),
    },
    (b'NI_AALPro.lvlib', b'Analysis', b'5stat.llb'): {
        (b'3D ANOVA.vi', None): ("math.statistics.anova.anova_3d", 176, 9, (
            (0, False, 2048, "array<f64>", "x"),
            (1, False, 2048, 'cluster<"Level A":i32,"Level B":i32,"Level C":i32>', "levels"),
            (2, False, 2048, "array<i32>", "index_a"),
            (3, False, 2048, "array<i32>", "index_b"),
            (4, False, 2560, "i32", "observations_per_cell"),
            (5, False, 2048, "array<i32>", "index_c"),
            (6, True, 2304, "array<f64,rank=2>", "info"),
            (7, True, 2304, 'cluster<"sig A":f64,"sig B":f64,"sig C":f64,"sig AB":f64,'
             '"sig AC":f64,"sig BC":f64,"sig ABC":f64>', "significance"),
            (8, True, 2304, "i32", "error"),
        )),
        (b'General Histogram.vi', None): ("math.statistics.general_histogram", 264, 16, (
            (0, False, 2048, "array<f64>", "x"),
            (4, True, 2304, 'cluster<"X Values":array<f64>,"Histogram: h(x)":array<i32>>', "graph"),
            (5, False, 133120, 'array<cluster<"lower":f64,"upper":f64,"inclusion":'
             'enum<"labview.enum.ef8ad76e4562649927f873b1",u32>>>', "bins"),
            (6, True, 2304, "array<i32>", "counts"),
            (7, False, 2560, "f64", "maximum"),
            (8, True, 2304, "array<f64>", "centers"),
            (9, False, 2560, "f64", "minimum"),
            (10, True, 2304, 'cluster<"total":i32,"below":i32,"above":i32>', "outside"),
            (11, False, 2560, "i32", "intervals"),
            (12, False, 2560, 'enum<"labview.enum.1afc61e9b8a32e3b7b55e396",u32>', "inclusion"),
            (15, True, 2304, "i32", "error"),
        )),
        (b'MSE.vi', None): (
            "math.statistics.mse", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'mse'),
                (2, False, 2048, 'array<f64>', 'x'),
                (3, False, 2048, 'array<f64>', 'y'),
            )),
        (b'Moment about Mean.vi', None): (
            "math.statistics.moment", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'moment'),
                (2, False, 2560, 'i32', 'order'),
                (3, False, 2048, 'array<f64>', 'x'),
            )),
        (b'Polynomial Interpolation.vi', None): (
            "math.interpolation.polynomial_interpolation", 80, 6, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'interpolation_error'),
                (2, True, 2304, 'f64', 'interpolation_value'),
                (3, False, 2560, 'f64', 'x_value'),
                (4, False, 2048, 'array<f64>', 'x'),
                (5, False, 2048, 'array<f64>', 'y'),
            )),
        (b'RMS (DBL).vi', None): (
            "math.statistics.rms", 18, 3, (
                (0, False, 2048, 'array<f64>', 'x'),
                (1, True, 2304, 'f64', 'rms'),
                (2, True, 2304, 'i32', 'error'),
            )),
        (b'RMS.vi', b'RMS (DBL).vi'): (
            "math.statistics.rms", 18, 3, (
                (0, False, 2048, 'array<f64>', 'x'),
                (1, True, 2304, 'f64', 'rms'),
                (2, True, 2304, 'i32', 'error'),
            )),
        (b'Rational Interpolation.vi', None): (
            "math.interpolation.rational_interpolation", 80, 6, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'interpolation_error'),
                (2, True, 2304, 'f64', 'interpolation_value'),
                (3, False, 2560, 'f64', 'x_value'),
                (4, False, 2048, 'array<f64>', 'x'),
                (5, False, 2048, 'array<f64>', 'y'),
            )),
        (b'Spline Interpolant.vi', None): (
            "math.interpolation.spline_interpolant", 72, 6, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'array<f64>', 'interpolant'),
                (2, False, 2560, 'f64', 'final_boundary'),
                (3, False, 2560, 'f64', 'initial_boundary'),
                (4, False, 2048, 'array<f64>', 'x'),
                (5, False, 2048, 'array<f64>', 'y'),
            )),
        (b'Spline Interpolation.vi', None): (
            "math.interpolation.spline_interpolation", 72, 6, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'interpolation_value'),
                (2, False, 2560, 'f64', 'x_value'),
                (3, False, 2048, 'array<f64>', 'interpolant'),
                (4, False, 2048, 'array<f64>', 'x'),
                (5, False, 2048, 'array<f64>', 'y'),
            )),
    },
    (b'NI_AALPro.lvlib', b'Analysis', b'6fits.llb'): {
        (b'Confidence Interval (Exp).vi', None): (
            "math.fitting.exponential_fit_intervals", 264, 16, (
                (0, False, 2048, 'array<f64>', 'y'),
                (1, False, 2048, 'f64', 'confidence_level'),
                (4, True, 2304, 'array<f64>', 'upper_bound'),
                (5, False, 2048, 'array<f64>', 'x'),
                (6, True, 2304, 'array<f64>', 'lower_bound'),
                (7, False, 2048, 'array<f64>', 'weight'),
                (8, True, 2304, 'f64', 'delta_amplitude'),
                (9, False, 2048, 'f64', 'amplitude'),
                (10, True, 2304, 'f64', 'delta_damping'),
                (11, False, 2048, 'f64', 'damping'),
                (15, True, 2304, 'i32', 'error'),
            )),
        (b'Confidence Interval (Gauss).vi', None): (
            "math.fitting.gaussian_fit_intervals", 264, 16, (
                (0, False, 2048, 'array<f64>', 'y'),
                (1, False, 2048, 'f64', 'confidence_level'),
                (4, True, 2304, 'array<f64>', 'upper_bound'),
                (5, False, 2048, 'array<f64>', 'x'),
                (6, True, 2304, 'array<f64>', 'lower_bound'),
                (7, False, 2048, 'array<f64>', 'weight'),
                (8, True, 2304, 'f64', 'delta_amplitude'),
                (9, False, 2048, 'f64', 'amplitude'),
                (10, True, 2304, 'f64', 'delta_center'),
                (11, False, 2048, 'f64', 'center'),
                (12, False, 2048, 'f64', 'standard_deviation'),
                (14, True, 2304, 'f64', 'delta_standard_deviation'),
                (15, True, 2304, 'i32', 'error'),
            )),
        (b'Confidence Interval (Linear).vi', None): (
            "math.fitting.linear_fit_intervals", 264, 16, (
                (0, False, 2048, 'array<f64>', 'y'),
                (1, False, 2048, 'f64', 'confidence_level'),
                (4, True, 2304, 'array<f64>', 'upper_bound'),
                (5, False, 2048, 'array<f64>', 'x'),
                (6, True, 2304, 'array<f64>', 'lower_bound'),
                (7, False, 2048, 'array<f64>', 'weight'),
                (8, True, 2304, 'f64', 'delta_slope'),
                (9, False, 2048, 'f64', 'slope'),
                (10, True, 2304, 'f64', 'delta_intercept'),
                (11, False, 2048, 'f64', 'intercept'),
                (15, True, 2304, 'i32', 'error'),
            )),
        (b'Confidence Interval (Log).vi', None): (
            "math.fitting.logarithm_fit_intervals", 264, 16, (
                (0, False, 2048, 'array<f64>', 'y'),
                (1, False, 2048, 'f64', 'confidence_level'),
                (4, True, 2304, 'array<f64>', 'upper_bound'),
                (5, False, 2048, 'array<f64>', 'x'),
                (6, True, 2304, 'array<f64>', 'lower_bound'),
                (7, False, 2048, 'array<f64>', 'weight'),
                (8, True, 2304, 'f64', 'delta_amplitude'),
                (9, False, 2048, 'f64', 'amplitude'),
                (10, True, 2304, 'f64', 'delta_scale'),
                (11, False, 2048, 'f64', 'scale'),
                (12, False, 2048, 'f64', 'base'),
                (15, True, 2304, 'i32', 'error'),
            )),
        (b'Confidence Interval (Polynomial).vi', None): (
            "math.fitting.polynomial_fit_intervals", 264, 16, (
                (0, False, 2048, 'array<f64>', 'y'),
                (1, False, 2048, 'f64', 'confidence_level'),
                (4, True, 2304, 'array<f64>', 'upper_bound'),
                (5, False, 2048, 'array<f64>', 'x'),
                (6, True, 2304, 'array<f64>', 'lower_bound'),
                (7, False, 2048, 'array<f64>', 'weight'),
                (8, True, 2304, 'array<f64>', 'delta_coefficients'),
                (9, False, 2048, 'array<f64>', 'coefficients'),
                (15, True, 2304, 'i32', 'error'),
            )),
        (b'Confidence Interval (Power).vi', None): (
            "math.fitting.power_fit_intervals", 264, 16, (
                (0, False, 2048, 'array<f64>', 'y'),
                (1, False, 2048, 'f64', 'confidence_level'),
                (4, True, 2304, 'array<f64>', 'upper_bound'),
                (5, False, 2048, 'array<f64>', 'x'),
                (6, True, 2304, 'array<f64>', 'lower_bound'),
                (7, False, 2048, 'array<f64>', 'weight'),
                (8, True, 2304, 'f64', 'delta_amplitude'),
                (9, False, 2048, 'f64', 'amplitude'),
                (10, True, 2304, 'f64', 'delta_power'),
                (11, False, 2048, 'f64', 'power'),
                (15, True, 2304, 'i32', 'error'),
            )),
        (b'Cubic Spline Fit.vi', None): (
            "math.fitting.cubic_spline_fit", 264, 16, (
                (0, False, 68096, 'array<f64>', 'y'),
                (4, True, 3328, 'array<f64>', 'best_fit'),
                (5, False, 2048, 'array<f64>', 'x'),
                (7, False, 2048, 'array<f64>', 'weight'),
                (9, False, 2048, 'f64', 'balance_parameter'),
                (11, False, 2048, 'array<f64>', 'smoothness'),
                (15, True, 2304, 'i32', 'error'),
            )),
        (b'Exponential Fit Intervals.vi', b'Confidence Interval (Exp).vi'): (
            "math.fitting.exponential_fit_intervals", 264, 16, (
                (0, False, 2048, 'array<f64>', 'y'),
                (1, False, 2048, 'f64', 'confidence_level'),
                (4, True, 2304, 'array<f64>', 'upper_bound'),
                (5, False, 2048, 'array<f64>', 'x'),
                (6, True, 2304, 'array<f64>', 'lower_bound'),
                (7, False, 2048, 'array<f64>', 'weight'),
                (8, True, 2304, 'f64', 'delta_amplitude'),
                (9, False, 2048, 'f64', 'amplitude'),
                (10, True, 2304, 'f64', 'delta_damping'),
                (11, False, 2048, 'f64', 'damping'),
                (15, True, 2304, 'i32', 'error'),
            )),
        (b'Gaussian Peak Fit Intervals.vi', b'Confidence Interval (Gauss).vi'): (
            "math.fitting.gaussian_fit_intervals", 264, 16, (
                (0, False, 2048, 'array<f64>', 'y'),
                (1, False, 2048, 'f64', 'confidence_level'),
                (4, True, 2304, 'array<f64>', 'upper_bound'),
                (5, False, 2048, 'array<f64>', 'x'),
                (6, True, 2304, 'array<f64>', 'lower_bound'),
                (7, False, 2048, 'array<f64>', 'weight'),
                (8, True, 2304, 'f64', 'delta_amplitude'),
                (9, False, 2048, 'f64', 'amplitude'),
                (10, True, 2304, 'f64', 'delta_center'),
                (11, False, 2048, 'f64', 'center'),
                (12, False, 2048, 'f64', 'standard_deviation'),
                (14, True, 2304, 'f64', 'delta_standard_deviation'),
                (15, True, 2304, 'i32', 'error'),
            )),
        (b'Goodness of Fit.vi', None): (
            "math.fitting.goodness_of_fit", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'rmse'),
                (2, True, 2304, 'f64', 'r_square'),
                (3, True, 2304, 'f64', 'sse'),
                (8, False, 2048, 'i32', 'degree_of_freedom'),
                (9, False, 2048, 'array<f64>', 'weight'),
                (10, False, 2048, 'array<f64>', 'best_fit'),
                (11, False, 2048, 'array<f64>', 'y'),
            )),
        (b'Linear Fit Intervals.vi', b'Confidence Interval (Linear).vi'): (
            "math.fitting.linear_fit_intervals", 264, 16, (
                (0, False, 2048, 'array<f64>', 'y'),
                (1, False, 2048, 'f64', 'confidence_level'),
                (4, True, 2304, 'array<f64>', 'upper_bound'),
                (5, False, 2048, 'array<f64>', 'x'),
                (6, True, 2304, 'array<f64>', 'lower_bound'),
                (7, False, 2048, 'array<f64>', 'weight'),
                (8, True, 2304, 'f64', 'delta_slope'),
                (9, False, 2048, 'f64', 'slope'),
                (10, True, 2304, 'f64', 'delta_intercept'),
                (11, False, 2048, 'f64', 'intercept'),
                (15, True, 2304, 'i32', 'error'),
            )),
        (b'Logarithm Fit Intervals.vi', b'Confidence Interval (Log).vi'): (
            "math.fitting.logarithm_fit_intervals", 264, 16, (
                (0, False, 2048, 'array<f64>', 'y'),
                (1, False, 2048, 'f64', 'confidence_level'),
                (4, True, 2304, 'array<f64>', 'upper_bound'),
                (5, False, 2048, 'array<f64>', 'x'),
                (6, True, 2304, 'array<f64>', 'lower_bound'),
                (7, False, 2048, 'array<f64>', 'weight'),
                (8, True, 2304, 'f64', 'delta_amplitude'),
                (9, False, 2048, 'f64', 'amplitude'),
                (10, True, 2304, 'f64', 'delta_scale'),
                (11, False, 2048, 'f64', 'scale'),
                (12, False, 2048, 'f64', 'base'),
                (15, True, 2304, 'i32', 'error'),
            )),
        (b'Polynomial Fit Intervals.vi', b'Confidence Interval (Polynomial).vi'): (
            "math.fitting.polynomial_fit_intervals", 264, 16, (
                (0, False, 2048, 'array<f64>', 'y'),
                (1, False, 2048, 'f64', 'confidence_level'),
                (4, True, 2304, 'array<f64>', 'upper_bound'),
                (5, False, 2048, 'array<f64>', 'x'),
                (6, True, 2304, 'array<f64>', 'lower_bound'),
                (7, False, 2048, 'array<f64>', 'weight'),
                (8, True, 2304, 'array<f64>', 'delta_coefficients'),
                (9, False, 2048, 'array<f64>', 'coefficients'),
                (15, True, 2304, 'i32', 'error'),
            )),
        (b'Power Fit Intervals.vi', b'Confidence Interval (Power).vi'): (
            "math.fitting.power_fit_intervals", 264, 16, (
                (0, False, 2048, 'array<f64>', 'y'),
                (1, False, 2048, 'f64', 'confidence_level'),
                (4, True, 2304, 'array<f64>', 'upper_bound'),
                (5, False, 2048, 'array<f64>', 'x'),
                (6, True, 2304, 'array<f64>', 'lower_bound'),
                (7, False, 2048, 'array<f64>', 'weight'),
                (8, True, 2304, 'f64', 'delta_amplitude'),
                (9, False, 2048, 'f64', 'amplitude'),
                (10, True, 2304, 'f64', 'delta_power'),
                (11, False, 2048, 'f64', 'power'),
                (15, True, 2304, 'i32', 'error'),
            )),
    },
    (b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb'): {
        (b'Cholesky Factorization.vi', b'Real Cholesky Factorization.vi'): (
            "math.linear_algebra.cholesky", 18, 3, (
                (0, False, 2560, 'array<f64,rank=2>', 'a'),
                (1, True, 3328, 'array<f64,rank=2>', 'result'),
                (2, True, 2304, 'i32', 'error'),
            )),
        (b'Create Real Matrix From Eigenvalues.vi', None): (
            "math.linear_algebra.real_matrix_from_eigenvalues", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'array<f64,rank=2>', 'result'),
                (3, False, 2048, 'array<c64>', 'eigenvalues'),
            )),
        (b'Create Special Matrix.vi', b'Create Special Real Matrix.vi'): (
            "math.linear_algebra.special_matrix", 192, 7, (
                (0, False, 2048, 'i32', 'matrix_type'),
                (1, False, 2560, 'i32', 'matrix_size'),
                (3, False, 68096, 'array<f64>', 'x'),
                (4, False, 2048, 'array<f64>', 'y'),
                (5, True, 2304, 'array<f64,rank=2>', 'result'),
                (6, True, 2304, 'i32', 'error'),
            )),
        (b'Create Special Real Matrix.vi', None): (
            "math.linear_algebra.special_matrix", 192, 7, (
                (0, False, 2048, 'i32', 'matrix_type'),
                (1, False, 2560, 'i32', 'matrix_size'),
                (3, False, 68096, 'array<f64>', 'x'),
                (4, False, 2048, 'array<f64>', 'y'),
                (5, True, 2304, 'array<f64,rank=2>', 'result'),
                (6, True, 2304, 'i32', 'error'),
            )),
        (b'Matrix Characteristic Polynomial.vi', b'Real Characteristic Polynomial.vi'): (
            "math.linear_algebra.characteristic_polynomial", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'array<f64>', 'result'),
                (3, False, 2048, 'array<f64,rank=2>', 'a'),
            )),
        (b'Real Characteristic Polynomial.vi', None): (
            "math.linear_algebra.characteristic_polynomial", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'array<f64>', 'result'),
                (3, False, 2048, 'array<f64,rank=2>', 'a'),
            )),
        (b'Real Cholesky Factorization.vi', None): (
            "math.linear_algebra.cholesky", 18, 3, (
                (0, False, 2560, 'array<f64,rank=2>', 'a'),
                (1, True, 3328, 'array<f64,rank=2>', 'result'),
                (2, True, 2304, 'i32', 'error'),
            )),
    },
    (b'NI_AALPro.lvlib', b'Analysis', b'8numeric.llb'): {
        (b'1D Numeric Integration.vi', None): (
            "math.calculus.numeric_integration", 56, 5, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'result'),
                (2, False, 2560, 'i32', 'integration_method'),
                (3, False, 2560, 'f64', 'dt'),
                (4, False, 2048, 'array<f64>', 'input_array'),
            )),
        (b'1D Quadrature (Formula).vi', None): (
            "math.calculus.quadrature", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'f64', 'result'),
                (8, False, 2048, 'f64', 'tolerance'),
                (9, False, 2048, 'f64', 'lower_limit'),
                (10, False, 2048, 'f64', 'upper_limit'),
                (11, False, 2560, 'string', 'integrand'),
            )),
        (b'Numeric Integration.vi', b'1D Numeric Integration.vi'): (
            "math.calculus.numeric_integration", 56, 5, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'result'),
                (2, False, 2560, 'i32', 'integration_method'),
                (3, False, 2560, 'f64', 'dt'),
                (4, False, 2048, 'array<f64>', 'input_array'),
            )),
        (b'Uneven Numeric Integration.vi', None): (
            "math.calculus.uneven_numeric_integration", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'f64', 'result'),
                (10, False, 133120, 'array<f64>', 't'),
                (11, False, 68096, 'array<f64>', 'x'),
            )),
    },
    (b'NI_AALPro.lvlib', b'Analysis', b'_algsub.llb'): {
        (b'Matrix Condition Number.vi', b'Real Matrix Condition Number.vi'): (
            "math.linear_algebra.condition_number", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'result'),
                (2, False, 2560, 'i32', 'norm_type'),
                (3, False, 2048, 'array<f64,rank=2>', 'a'),
            )),
        (b'Matrix Norm.vi', b'Real Matrix Norm.vi'): (
            "math.linear_algebra.matrix_norm", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'result'),
                (2, False, 2560, 'i32', 'norm_type'),
                (3, False, 2048, 'array<f64,rank=2>', 'a'),
            )),
        (b'Matrix Rank.vi', b'Real Matrix Rank.vi'): (
            "math.linear_algebra.matrix_rank", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'i32', 'result'),
                (2, False, 2560, 'f64', 'tolerance'),
                (3, False, 2048, 'array<f64,rank=2>', 'a'),
            )),
        (b'PseudoInverse Matrix.vi', b'Real PseudoInverse Matrix.vi'): (
            "math.linear_algebra.pseudoinverse", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 3331, 'array<f64,rank=2>', 'result'),
                (2, False, 2560, 'f64', 'tolerance'),
                (3, False, 2560, 'array<f64,rank=2>', 'a'),
            )),
        (b'Real Matrix Condition Number.vi', None): (
            "math.linear_algebra.condition_number", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'result'),
                (2, False, 2560, 'i32', 'norm_type'),
                (3, False, 2048, 'array<f64,rank=2>', 'a'),
            )),
        (b'Real Matrix Norm.vi', None): (
            "math.linear_algebra.matrix_norm", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'result'),
                (2, False, 2560, 'i32', 'norm_type'),
                (3, False, 2048, 'array<f64,rank=2>', 'a'),
            )),
        (b'Real Matrix Rank.vi', None): (
            "math.linear_algebra.matrix_rank", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'i32', 'result'),
                (2, False, 2560, 'f64', 'tolerance'),
                (3, False, 2048, 'array<f64,rank=2>', 'a'),
            )),
        (b'Real Matrix Trace.vi', None): (
            "math.linear_algebra.trace", 18, 3, (
                (0, False, 2048, 'array<f64,rank=2>', 'a'),
                (1, True, 2304, 'f64', 'result'),
                (2, True, 2304, 'i32', 'error'),
            )),
        (b'Real PseudoInverse Matrix.vi', None): (
            "math.linear_algebra.pseudoinverse", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 3331, 'array<f64,rank=2>', 'result'),
                (2, False, 2560, 'f64', 'tolerance'),
                (3, False, 2560, 'array<f64,rank=2>', 'a'),
            )),
        (b'Test Matrix Type.vi', b'Test Real Matrix Type.vi'): (
            "math.linear_algebra.test_matrix_type", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'bool', 'result'),
                (9, False, 2048, 'f64', 'tolerance'),
                (10, False, 2048, 'i32', 'matrix_type'),
                (11, False, 2048, 'array<f64,rank=2>', 'a'),
            )),
        (b'Test Real Matrix Type.vi', None): (
            "math.linear_algebra.test_matrix_type", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'bool', 'result'),
                (9, False, 2048, 'f64', 'tolerance'),
                (10, False, 2048, 'i32', 'matrix_type'),
                (11, False, 2048, 'array<f64,rank=2>', 'a'),
            )),
        (b'Trace.vi', b'Real Matrix Trace.vi'): (
            "math.linear_algebra.trace", 18, 3, (
                (0, False, 2048, 'array<f64,rank=2>', 'a'),
                (1, True, 2304, 'f64', 'result'),
                (2, True, 2304, 'i32', 'error'),
            )),
    },
    (b'NI_AALPro.lvlib', b'Analysis', b'coordinate.llb'): {
        (b'2D Cartesian Coordinate Rotation (Scalar).vi', None): (
            "math.geometry.rotation_2d", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'f64', 'y_out'),
                (3, True, 2304, 'f64', 'x_out'),
                (9, False, 2048, 'f64', 'theta'),
                (10, False, 2048, 'f64', 'y'),
                (11, False, 2048, 'f64', 'x'),
            )),
        (b'3D Coordinate Conversion (Scalar).vi', None): (
            "math.geometry.coordinate_conversion_3d", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'axis3_out'),
                (2, True, 2304, 'f64', 'axis2_out'),
                (3, True, 2304, 'f64', 'axis1_out'),
                (8, False, 2048, 'u16', 'conversion_type'),
                (9, False, 2048, 'f64', 'axis3'),
                (10, False, 2048, 'f64', 'axis2'),
                (11, False, 2048, 'f64', 'axis1'),
            )),
        (b'Cross Product.vi', None): (
            "math.geometry.cross_product", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<f64>', 'cross'),
                (10, False, 133120, 'array<f64>', 'b'),
                (11, False, 133120, 'array<f64>', 'a'),
            )),
    },
    (b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb'): {
        (b'1D Linear Evaluation (DBL).vi', None): (
            "math.polynomial.linear_evaluate", 56, 5, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 3332, 'array<f64>', 'result'),
                (2, False, 2048, 'f64', 'b'),
                (3, False, 2048, 'f64', 'a'),
                (4, False, 68096, 'array<f64>', 'x'),
            )),
        (b'Create Polynomial From Roots (DBL).vi', None): (
            "math.polynomial.from_roots", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<f64>', 'result'),
                (11, False, 68096, 'array<f64>', 'roots'),
            )),
        (b'Create Polynomial From Roots.vi', b'Create Polynomial From Roots (DBL).vi'): (
            "math.polynomial.from_roots", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<f64>', 'result'),
                (11, False, 68096, 'array<f64>', 'roots'),
            )),
        (b'Evaluate Polynomial with Matrix (DBL).vi', None): (
            "math.polynomial.matrix_evaluate", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'array<f64,rank=2>', 'result'),
                (2, False, 133120, 'array<f64>', 'p'),
                (3, False, 2048, 'array<f64,rank=2>', 'a'),
            )),
        (b'Evaluate Polynomial with Matrix.vi', b'Evaluate Polynomial with Matrix (DBL).vi'): (
            "math.polynomial.matrix_evaluate", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'array<f64,rank=2>', 'result'),
                (2, False, 133120, 'array<f64>', 'p'),
                (3, False, 2048, 'array<f64,rank=2>', 'a'),
            )),
        (b'GCD of P(x) and Q(x) (DBL).vi', None): (
            "math.polynomial.gcd", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<f64>', 'result'),
                (8, False, 2048, 'u16', 'algorithm'),
                (9, False, 2048, 'f64', 'tolerance'),
                (10, False, 133120, 'array<f64>', 'q'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'GCD of P(x) and Q(x).vi', b'GCD of P(x) and Q(x) (DBL).vi'): (
            "math.polynomial.gcd", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<f64>', 'result'),
                (8, False, 2048, 'u16', 'algorithm'),
                (9, False, 2048, 'f64', 'tolerance'),
                (10, False, 133120, 'array<f64>', 'q'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'Indefinite Integral of Polynomial (DBL).vi', None): (
            "math.polynomial.primitive", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<f64>', 'result'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'Indefinite Integral of Polynomial.vi', b'Indefinite Integral of Polynomial (DBL).vi'): (
            "math.polynomial.primitive", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<f64>', 'result'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'Integral of Polynomial over [a,b].vi', None): (
            "math.polynomial.integral", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'f64', 'result'),
                (9, False, 2048, 'f64', 'end'),
                (10, False, 2048, 'f64', 'start'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'LCM of P(x) and Q(x) (DBL).vi', None): (
            "math.polynomial.lcm", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<f64>', 'result'),
                (8, False, 2048, 'u16', 'algorithm'),
                (9, False, 2048, 'f64', 'tolerance'),
                (10, False, 133120, 'array<f64>', 'q'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'LCM of P(x) and Q(x).vi', b'LCM of P(x) and Q(x) (DBL).vi'): (
            "math.polynomial.lcm", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<f64>', 'result'),
                (8, False, 2048, 'u16', 'algorithm'),
                (9, False, 2048, 'f64', 'tolerance'),
                (10, False, 133120, 'array<f64>', 'q'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'Linear Evaluation.vi', b'1D Linear Evaluation (DBL).vi'): (
            "math.polynomial.linear_evaluate", 56, 5, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 3332, 'array<f64>', 'result'),
                (2, False, 2048, 'f64', 'b'),
                (3, False, 2048, 'f64', 'a'),
                (4, False, 68096, 'array<f64>', 'x'),
            )),
        (b'Negative Feedback with Rational Polynomials (DBL).vi', None): (
            "math.polynomial.negative_feedback", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64>', 'denominator_out'),
                (3, True, 2304, 'array<f64>', 'numerator_out'),
                (8, False, 2048, 'array<f64>', 'denominator2'),
                (9, False, 2048, 'array<f64>', 'numerator2'),
                (10, False, 2048, 'array<f64>', 'denominator'),
                (11, False, 2048, 'array<f64>', 'numerator'),
            )),
        (b'Negative Feedback with Rational Polynomials.vi', b'Negative Feedback with Rational Polynomials (DBL).vi'): (
            "math.polynomial.negative_feedback", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64>', 'denominator_out'),
                (3, True, 2304, 'array<f64>', 'numerator_out'),
                (8, False, 2048, 'array<f64>', 'denominator2'),
                (9, False, 2048, 'array<f64>', 'numerator2'),
                (10, False, 2048, 'array<f64>', 'denominator'),
                (11, False, 2048, 'array<f64>', 'numerator'),
            )),
        (b'Normalize with Highest Den Term (DBL).vi', None): (
            "math.polynomial.normalize_high", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64>', 'denominator_out'),
                (3, True, 2304, 'array<f64>', 'numerator_out'),
                (10, False, 133120, 'array<f64>', 'denominator'),
                (11, False, 133120, 'array<f64>', 'numerator'),
            )),
        (b'Normalize with Highest Den Term.vi', b'Normalize with Highest Den Term (DBL).vi'): (
            "math.polynomial.normalize_high", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64>', 'denominator_out'),
                (3, True, 2304, 'array<f64>', 'numerator_out'),
                (10, False, 133120, 'array<f64>', 'denominator'),
                (11, False, 133120, 'array<f64>', 'numerator'),
            )),
        (b'Normalize with Lowest Den Term (DBL).vi', None): (
            "math.polynomial.normalize_low", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64>', 'denominator_out'),
                (3, True, 2304, 'array<f64>', 'numerator_out'),
                (10, False, 133120, 'array<f64>', 'denominator'),
                (11, False, 133120, 'array<f64>', 'numerator'),
            )),
        (b'Normalize with Lowest Den Term.vi', b'Normalize with Lowest Den Term (DBL).vi'): (
            "math.polynomial.normalize_low", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64>', 'denominator_out'),
                (3, True, 2304, 'array<f64>', 'numerator_out'),
                (10, False, 133120, 'array<f64>', 'denominator'),
                (11, False, 133120, 'array<f64>', 'numerator'),
            )),
        (b'Order of Polynomial (DBL).vi', None): (
            "math.polynomial.order", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'i32', 'order'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'Order of Polynomial.vi', b'Order of Polynomial (DBL).vi'): (
            "math.polynomial.order", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'i32', 'order'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'Polynomial Real Zeros Counter.vi', None): (
            "math.polynomial.real_zeros", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'i32', 'count'),
                (9, False, 2048, 'f64', 'end'),
                (10, False, 2048, 'f64', 'start'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'Positive Feedback with Rational Polynomials (DBL).vi', None): (
            "math.polynomial.positive_feedback", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64>', 'denominator_out'),
                (3, True, 2304, 'array<f64>', 'numerator_out'),
                (8, False, 2048, 'array<f64>', 'denominator2'),
                (9, False, 2048, 'array<f64>', 'numerator2'),
                (10, False, 2048, 'array<f64>', 'denominator'),
                (11, False, 2048, 'array<f64>', 'numerator'),
            )),
        (b'Positive Feedback with Rational Polynomials.vi', b'Positive Feedback with Rational Polynomials (DBL).vi'): (
            "math.polynomial.positive_feedback", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64>', 'denominator_out'),
                (3, True, 2304, 'array<f64>', 'numerator_out'),
                (8, False, 2048, 'array<f64>', 'denominator2'),
                (9, False, 2048, 'array<f64>', 'numerator2'),
                (10, False, 2048, 'array<f64>', 'denominator'),
                (11, False, 2048, 'array<f64>', 'numerator'),
            )),
        (b'Remove Residue from Denominator (DBL).vi', None): (
            "math.polynomial.remove_residue", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 3338, 'array<f64>', 'denominator_out'),
                (3, True, 2304, 'array<f64>', 'numerator_out'),
                (10, False, 68096, 'array<f64>', 'denominator'),
                (11, False, 133120, 'array<f64>', 'numerator'),
            )),
        (b'Remove Residue from Denominator.vi', b'Remove Residue from Denominator (DBL).vi'): (
            "math.polynomial.remove_residue", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 3338, 'array<f64>', 'denominator_out'),
                (3, True, 2304, 'array<f64>', 'numerator_out'),
                (10, False, 68096, 'array<f64>', 'denominator'),
                (11, False, 133120, 'array<f64>', 'numerator'),
            )),
        (b'Remove Zero Coefficients (DBL).vi', None): (
            "math.polynomial.remove_zeros", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'i32', 'removed'),
                (3, True, 2304, 'array<f64>', 'result'),
                (9, False, 2048, 'u16', 'threshold_type'),
                (10, False, 2560, 'f64', 'threshold'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'Remove Zero Coefficients.vi', b'Remove Zero Coefficients (DBL).vi'): (
            "math.polynomial.remove_zeros", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'i32', 'removed'),
                (3, True, 2304, 'array<f64>', 'result'),
                (9, False, 2048, 'u16', 'threshold_type'),
                (10, False, 2560, 'f64', 'threshold'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'nth Derivative of Polynomial (DBL).vi', None): (
            "math.polynomial.derivative", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<f64>', 'result'),
                (10, False, 2048, 'i32', 'order'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'nth Derivative of Polynomial.vi', b'nth Derivative of Polynomial (DBL).vi'): (
            "math.polynomial.derivative", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<f64>', 'result'),
                (10, False, 2048, 'i32', 'order'),
                (11, False, 133120, 'array<f64>', 'p'),
            )),
        (b'nth Derivative of Rational Polynomial (DBL).vi', None): (
            "math.polynomial.rational_derivative", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64>', 'denominator_out'),
                (3, True, 2304, 'array<f64>', 'numerator_out'),
                (9, False, 2560, 'i32', 'order'),
                (10, False, 133120, 'array<f64>', 'denominator'),
                (11, False, 133120, 'array<f64>', 'numerator'),
            )),
        (b'nth Derivative of Rational Polynomial.vi', b'nth Derivative of Rational Polynomial (DBL).vi'): (
            "math.polynomial.rational_derivative", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64>', 'denominator_out'),
                (3, True, 2304, 'array<f64>', 'numerator_out'),
                (9, False, 2560, 'i32', 'order'),
                (10, False, 133120, 'array<f64>', 'denominator'),
                (11, False, 133120, 'array<f64>', 'numerator'),
            )),
    },
    (b'NI_AAL_Angle.lvlib', b'Analysis', b'coordinate.llb'): {
        (b'Absolute Angle Difference (scalar).vi', None): (
            "math.geometry.absolute_angle_difference", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 3339, 'f64', 'angle_out'),
                (7, False, 2048, 'i32', 'angle_units'),
                (10, False, 4608, 'f64', 'b'),
                (11, False, 4608, 'f64', 'a'),
            )),
        (b'Absolute Angle Difference.vi', b'Absolute Angle Difference (scalar).vi'): (
            "math.geometry.absolute_angle_difference", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 3339, 'f64', 'angle_out'),
                (7, False, 2048, 'i32', 'angle_units'),
                (10, False, 4608, 'f64', 'b'),
                (11, False, 4608, 'f64', 'a'),
            )),
        (b'Angle Rotation (scalar).vi', None): (
            "math.geometry.angle_rotation", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 3339, 'f64', 'angle_out'),
                (7, False, 2048, 'i32', 'angle_units'),
                (9, False, 2048, 'u16', 'angle_range'),
                (10, False, 4096, 'f64', 'delta'),
                (11, False, 4608, 'f64', 'angle'),
            )),
        (b'Angle Rotation.vi', b'Angle Rotation (scalar).vi'): (
            "math.geometry.angle_rotation", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 3339, 'f64', 'angle_out'),
                (7, False, 2048, 'i32', 'angle_units'),
                (9, False, 2048, 'u16', 'angle_range'),
                (10, False, 4096, 'f64', 'delta'),
                (11, False, 4608, 'f64', 'angle'),
            )),
        (b'Check for Included Angle (scalar).vi', None): (
            "math.geometry.included_angle", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'bool', 'included'),
                (3, True, 3339, 'f64', 'angle_out'),
                (6, False, 2560, 'bool', 'coerce_angle'),
                (7, False, 2048, 'i32', 'angle_units'),
                (8, False, 2048, 'u16', 'angle_range'),
                (9, False, 4096, 'f64', 'end'),
                (10, False, 4608, 'f64', 'start'),
                (11, False, 4608, 'f64', 'angle'),
            )),
        (b'Check for Included Angle.vi', b'Check for Included Angle (scalar).vi'): (
            "math.geometry.included_angle", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'bool', 'included'),
                (3, True, 3339, 'f64', 'angle_out'),
                (6, False, 2560, 'bool', 'coerce_angle'),
                (7, False, 2048, 'i32', 'angle_units'),
                (8, False, 2048, 'u16', 'angle_range'),
                (9, False, 4096, 'f64', 'end'),
                (10, False, 4608, 'f64', 'start'),
                (11, False, 4608, 'f64', 'angle'),
            )),
        (b'Wrap Angle (scalar).vi', None): (
            "math.geometry.wrap_angle", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 3339, 'f64', 'angle_out'),
                (7, False, 2048, 'i32', 'angle_units'),
                (10, False, 2048, 'u16', 'angle_range'),
                (11, False, 4608, 'f64', 'angle'),
            )),
        (b'Wrap Angle.vi', b'Wrap Angle (scalar).vi'): (
            "math.geometry.wrap_angle", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 3339, 'f64', 'angle_out'),
                (7, False, 2048, 'i32', 'angle_units'),
                (10, False, 2048, 'u16', 'angle_range'),
                (11, False, 4608, 'f64', 'angle'),
            )),
    },
    (b'NI_AAL_Geometry.lvlib', b'Analysis', b'geometry.llb'): {
        (b'Contour Line (Scalar).vi', None): _contour_binding("single"),
        (b'Contour Line (Array).vi', None): _contour_binding("multiple"),
        (b'Contour Line (Number of Heights).vi', None): _contour_binding("automatic"),
        (b'Contour Line.vi', b'Contour Line (Number of Heights).vi'): _contour_binding("automatic"),
        (b'Delaunay Triangulation.vi', None): (
            "math.geometry.delaunay_triangulation", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<i32,rank=2>', 'triangles'),
                (10, False, 4096, 'array<f64>', 'y'),
                (11, False, 4096, 'array<f64>', 'x'),
            )),
        (b'Voronoi Diagram.vi', None): (
            "math.geometry.voronoi_diagram", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'array<i32,rank=2>', 'edges'),
                (2, True, 2304, 'array<f64>', 'vertex_y'),
                (3, True, 2304, 'array<f64>', 'vertex_x'),
                (10, False, 4096, 'array<f64>', 'y'),
                (11, False, 4096, 'array<f64>', 'x'),
            )),
        (b'Convex Hull.vi', None): (
            "math.geometry.convex_hull", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<i32>', 'hull'),
                (10, False, 4096, 'array<f64>', 'y'),
                (11, False, 4096, 'array<f64>', 'x'),
            )),
        (b'Polygon Area.vi', None): (
            "math.geometry.polygon_area", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'f64', 'signed_area'),
                (10, False, 70144, 'array<f64>', 'y'),
                (11, False, 70144, 'array<f64>', 'x'),
            )),
    },
    (b'NI_AAL_Interpolation.lvlib', b'gmath', b'interp.llb'): {
        (b'Interpolate 2D Scattered (2D).vi', None): (
            "math.interpolation.interpolate_2d_scattered", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'array<f64,rank=2>', 'zi'),
                (6, False, 2048, 'array<f64,rank=2>', 'yi'),
                (7, False, 2048, 'i32', 'method'),
                (8, False, 2048, 'array<f64,rank=2>', 'xi'),
                (9, False, 133120, 'array<f64>', 'y'),
                (10, False, 133120, 'array<f64>', 'x'),
                (11, False, 133120, 'array<f64>', 'z'),
            )),
    },
    (b'NI_AAL_LinAlg.lvlib', b'Analysis', b'7linalg.llb'): {
        (b'Cholesky Factorization Rank-1 Update (DBL).vi', None): (
            "math.linear_algebra.cholesky_update", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 3339, 'array<f64,rank=2>', 'result'),
                (9, False, 2048, 'i32', 'method'),
                (10, False, 68096, 'array<f64>', 'x'),
                (11, False, 68096, 'array<f64,rank=2>', 'r'),
            )),
        (b'Cholesky Factorization Rank-1 Update.vi', b'Cholesky Factorization Rank-1 Update (DBL).vi'): (
            "math.linear_algebra.cholesky_update", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 3339, 'array<f64,rank=2>', 'result'),
                (9, False, 2048, 'i32', 'method'),
                (10, False, 68096, 'array<f64>', 'x'),
                (11, False, 68096, 'array<f64,rank=2>', 'r'),
            )),
    },
    (b'NI_AAL_MathFunc.lvlib', b'gmath', b'SpecialFunctions.llb'): {
        (b'Hankel Function Hv.vi', None): (
            "math.labview.hankel_cyl", 120, 12, (
                (3, True, 2304, 'c64', 'value'),
                (9, False, 2048, 'i32', 'type'),
                (10, False, 2048, 'f64', 'v'),
                (11, False, 2048, 'f64', 'x'),
            )),
        (b'Inverse Error Function Complement.vi', None): (
            "math.special.error_functions.erfcinv", 40, 4, (
                (1, True, 2304, 'f64', 'result'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Inverse Error Function.vi', None): (
            "math.special.error_functions.erfinv", 40, 4, (
                (1, True, 2304, 'f64', 'result'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Scaled Error Function Complement.vi', None): (
            "math.special.error_functions.erfcx", 40, 4, (
                (1, True, 3331, 'f64', 'result'),
                (3, False, 2560, 'f64', 'x'),
            )),
        (b'Spherical Hankel Function hn.vi', None): (
            "math.labview.hankel_sph", 120, 12, (
                (3, True, 2304, 'c64', 'value'),
                (9, False, 2048, 'i32', 'type'),
                (10, False, 2048, 'i32', 'n'),
                (11, False, 2048, 'f64', 'x'),
            )),
    },
    (b'NI_Gmath.lvlib', b'gmath', b'zero.llb'): {
        (b'Find All Zeros of f(x) (VI).vi', None): (
            "math.formula.roots_vi", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'values'),
                (3, True, 2304, 'array<f64>', 'zeros'),
                (4, False, 2560, 'variant', 'data'),
                (6, False, 2560, 'ref<"connectivity.document.strict",cluster<"in_x":f64,"in_data":variant,"out_value":f64>>', 'function'),
                (7, False, 2048, 'f64', 'accuracy'),
                (8, False, 2560, 'f64', 'end'),
                (9, False, 2560, 'f64', 'start'),
                (10, False, 2560, 'u16', 'algorithm'),
                (11, False, 2048, 'u16', 'step_type'),
            )),
        (b'Newton Raphson Zero Finder (VI).vi', None): (
            "math.formula.newton_vi", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'f64', 'value'),
                (3, True, 2304, 'f64', 'zero'),
                (6, False, 2048, 'variant', 'data'),
                (7, False, 2048, 'f64', 'accuracy'),
                (8, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_x":f64,"in_data":variant,"out_value":f64>>', 'function'),
                (9, False, 2560, 'f64', 'end'),
                (10, False, 2560, 'f64', 'start'),
                (11, False, 2560, 'f64', 'h'),
            )),
        (b'Ridders Zero Finder (VI).vi', None): (
            "math.formula.ridders_vi", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'f64', 'value'),
                (3, True, 2304, 'f64', 'zero'),
                (6, False, 2048, 'variant', 'data'),
                (8, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_x":f64,"in_data":variant,"out_value":f64>>', 'function'),
                (9, False, 2048, 'f64', 'end'),
                (10, False, 2048, 'f64', 'start'),
                (11, False, 2048, 'f64', 'accuracy'),
            )),
        (b'nD Nonlinear System Single Solution (VI).vi', None): (
            "math.formula.system_root_vi", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'values'),
                (3, True, 3338, 'array<f64>', 'zeros'),
                (7, False, 2048, 'f64', 'accuracy'),
                (8, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_x":array<f64>,"in_data":variant,"out_value":array<f64>>>', 'function'),
                (9, False, 2048, 'variant', 'data'),
                (10, False, 68096, 'array<f64>', 'start'),
                (11, False, 2048, 'f64', 'h'),
            )),
        (b'nD Nonlinear System Solver (VI).vi', None): (
            "math.formula.system_roots_vi", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64,rank=2>', 'values'),
                (3, True, 2304, 'array<f64,rank=2>', 'zeros'),
                (5, False, 2560, 'f64', 'accuracy'),
                (6, False, 2560, 'ref<"connectivity.document.strict",cluster<"in_x":array<f64>,"in_data":variant,"out_value":array<f64>>>', 'function'),
                (7, False, 2560, 'u32', 'trials'),
                (8, False, 2560, 'variant', 'data'),
                (9, False, 68096, 'array<f64>', 'end'),
                (10, False, 68096, 'array<f64>', 'start'),
                (11, False, 2560, 'f64', 'h'),
            )),
        (b'nD Nonlinear System Solver (Formula).vi', None): (
            "math.formula.system_roots", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64,rank=2>', 'values'),
                (3, True, 2304, 'array<f64,rank=2>', 'zeros'),
                (5, False, 2560, 'f64', 'accuracy'),
                (6, False, 68096, 'array<string>', 'formulas'),
                (7, False, 2560, 'u32', 'trials'),
                (8, False, 68096, 'array<string>', 'variables'),
                (9, False, 68096, 'array<f64>', 'end'),
                (10, False, 68096, 'array<f64>', 'start'),
                (11, False, 2560, 'f64', 'h'),
            )),
        (b'nD Nonlinear System Solver.vi', b'nD Nonlinear System Solver (Formula).vi'): (
            "math.formula.system_roots", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64,rank=2>', 'values'),
                (3, True, 2304, 'array<f64,rank=2>', 'zeros'),
                (5, False, 2560, 'f64', 'accuracy'),
                (6, False, 68096, 'array<string>', 'formulas'),
                (7, False, 2560, 'u32', 'trials'),
                (8, False, 68096, 'array<string>', 'variables'),
                (9, False, 68096, 'array<f64>', 'end'),
                (10, False, 68096, 'array<f64>', 'start'),
                (11, False, 2560, 'f64', 'h'),
            )),
        (b'nD Nonlinear System Single Solution (Formula).vi', None): (
            "math.formula.system_root", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'values'),
                (3, True, 3338, 'array<f64>', 'zeros'),
                (7, False, 2048, 'f64', 'accuracy'),
                (8, False, 68096, 'array<string>', 'formulas'),
                (9, False, 133120, 'array<string>', 'variables'),
                (10, False, 68096, 'array<f64>', 'start'),
                (11, False, 2560, 'f64', 'h'),
            )),
        (b'nD Nonlinear System Single Solution.vi', b'nD Nonlinear System Single Solution (Formula).vi'): (
            "math.formula.system_root", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'values'),
                (3, True, 3338, 'array<f64>', 'zeros'),
                (7, False, 2048, 'f64', 'accuracy'),
                (8, False, 68096, 'array<string>', 'formulas'),
                (9, False, 133120, 'array<string>', 'variables'),
                (10, False, 68096, 'array<f64>', 'start'),
                (11, False, 2560, 'f64', 'h'),
            )),
        (b'Find All Zeros of f(x) (Formula).vi', None): (
            "math.formula.all_zeros", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'values'),
                (3, True, 2304, 'array<f64>', 'zeros'),
                (6, False, 133120, 'string', 'formula'),
                (7, False, 2048, 'f64', 'accuracy'),
                (8, False, 2560, 'f64', 'end'),
                (9, False, 2048, 'f64', 'start'),
                (10, False, 2048, 'u16', 'algorithm'),
                (11, False, 2048, 'u16', 'step_type'),
            )),
        (b'Find All Zeros of f(x).vi', b'Find All Zeros of f(x) (Formula).vi'): (
            "math.formula.all_zeros", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'values'),
                (3, True, 2304, 'array<f64>', 'zeros'),
                (6, False, 133120, 'string', 'formula'),
                (7, False, 2048, 'f64', 'accuracy'),
                (8, False, 2560, 'f64', 'end'),
                (9, False, 2048, 'f64', 'start'),
                (10, False, 2048, 'u16', 'algorithm'),
                (11, False, 2048, 'u16', 'step_type'),
            )),
        (b'Newton Raphson Zero Finder (Formula).vi', None): (
            "math.formula.newton_raphson", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'f64', 'value'),
                (3, True, 2304, 'f64', 'zero'),
                (7, False, 2560, 'f64', 'accuracy'),
                (8, False, 68096, 'string', 'formula'),
                (9, False, 2560, 'f64', 'end'),
                (10, False, 2560, 'f64', 'start'),
                (11, False, 2560, 'f64', 'h'),
            )),
        (b'Newton Raphson Zero Finder.vi', b'Newton Raphson Zero Finder (Formula).vi'): (
            "math.formula.newton_raphson", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'f64', 'value'),
                (3, True, 2304, 'f64', 'zero'),
                (7, False, 2560, 'f64', 'accuracy'),
                (8, False, 68096, 'string', 'formula'),
                (9, False, 2560, 'f64', 'end'),
                (10, False, 2560, 'f64', 'start'),
                (11, False, 2560, 'f64', 'h'),
            )),
        (b'Ridders Zero Finder (Formula).vi', None): (
            "math.formula.ridders", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'f64', 'value'),
                (3, True, 2304, 'f64', 'zero'),
                (8, False, 68096, 'string', 'formula'),
                (9, False, 2560, 'f64', 'end'),
                (10, False, 2560, 'f64', 'start'),
                (11, False, 2560, 'f64', 'accuracy'),
            )),
        (b'Ridders Zero Finder.vi', b'Ridders Zero Finder (Formula).vi'): (
            "math.formula.ridders", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'f64', 'value'),
                (3, True, 2304, 'f64', 'zero'),
                (8, False, 68096, 'string', 'formula'),
                (9, False, 2560, 'f64', 'end'),
                (10, False, 2560, 'f64', 'start'),
                (11, False, 2560, 'f64', 'accuracy'),
            )),
    },
    (b'NI_Gmath.lvlib', b'gmath', b'2dexplo.llb'): {
        (b'Extrema of f(x1,x2).vi', None): (
            "math.formula.extrema_xy", 160, 10, (
                (0, False, 133120, 'array<f64>', 'end'),
                (1, False, 133120, 'array<f64>', 'start'),
                (2, False, 133120, 'string', 'formula'),
                (3, False, 133120, 'array<string>', 'variables'),
                (4, False, 2560, 'i32', 'trials'),
                (6, True, 2304, 'array<f64,rank=2>', 'minima'),
                (7, True, 2304, 'array<f64,rank=2>', 'maxima'),
                (8, True, 2304, 'i32', 'error'),
                (9, True, 2304, 'u32', 'ticks'),
            )),
        (b'Partial Derivatives of f(x1,x2).vi', None): (
            "math.formula.partial_derivatives", 170, 11, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64,rank=2>', 'derivative'),
                (3, True, 2304, 'array<f64>', 'x2_values'),
                (4, True, 2304, 'array<f64>', 'x1_values'),
                (5, False, 133120, 'array<string>', 'variables'),
                (6, False, 68096, 'string', 'formula'),
                (7, False, 2048, 'u16', 'axis'),
                (8, False, 2560, 'u32', 'points'),
                (9, False, 133120, 'array<f64>', 'end'),
                (10, False, 133120, 'array<f64>', 'start'),
            )),
        (b'Eval X-Y-Z(a,t1,t2).vi', None): (
            "math.formula.xyz_parameters", 170, 11, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'z_values'),
                (3, True, 2304, 'array<f64>', 'y_values'),
                (4, True, 2304, 'array<f64>', 'x_values'),
                (5, False, 68096, 'array<string>', 'variables'),
                (6, False, 133632, 'array<string>', 'formulas'),
                (7, False, 133120, 'array<cluster<"name":string,"value":f64>>', 'parameters'),
                (8, False, 2560, 'u32', 'points'),
                (9, False, 133120, 'array<f64>', 'end'),
                (10, False, 133120, 'array<f64>', 'start'),
            )),
        (b'Eval X-Y-Z(t1,t2).vi', None): (
            "math.formula.xyz", 160, 10, (
                (0, False, 68096, 'array<f64>', 'start'),
                (1, False, 2560, 'u32', 'points'),
                (2, False, 68096, 'array<f64>', 'end'),
                (3, False, 68096, 'array<string>', 'formulas'),
                (4, False, 68096, 'array<string>', 'variables'),
                (5, True, 2304, 'array<f64>', 'x_values'),
                (6, True, 2304, 'array<f64>', 'y_values'),
                (7, True, 2304, 'array<f64>', 'z_values'),
                (8, True, 2304, 'u32', 'ticks'),
                (9, True, 2304, 'i32', 'error'),
            )),
        (b'Eval y=f(a,x1,x2).vi', None): (
            "math.formula.surface_parameters", 232, 11, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64,rank=2>', 'y_values'),
                (3, True, 2304, 'array<f64>', 'x2_values'),
                (4, True, 2304, 'array<f64>', 'x1_values'),
                (5, False, 68096, 'array<string>', 'variables'),
                (6, False, 2560, 'u32', 'points'),
                (7, False, 68096, 'string', 'formula'),
                (8, False, 133120, 'array<cluster<"name":string,"value":f64>>', 'parameters'),
                (9, False, 133120, 'array<f64>', 'end'),
                (10, False, 133120, 'array<f64>', 'start'),
            )),
        (b'Eval y=f(x1,x2).vi', None): (
            "math.formula.surface", 160, 10, (
                (0, False, 133120, 'array<f64>', 'start'),
                (1, False, 2560, 'u32', 'points'),
                (2, False, 133120, 'array<f64>', 'end'),
                (3, False, 68096, 'string', 'formula'),
                (4, False, 133120, 'array<string>', 'variables'),
                (5, True, 2304, 'array<f64>', 'x1_values'),
                (6, True, 2304, 'array<f64>', 'x2_values'),
                (7, True, 2304, 'array<f64,rank=2>', 'y_values'),
                (8, True, 2304, 'u32', 'ticks'),
                (9, True, 2304, 'i32', 'error'),
            )),
    },
    (b'NI_Gmath.lvlib', b'gmath', b'1dexplo.llb'): {
        (b'Zeros and Extrema of f(x).vi', None): (
            "math.formula.zeros_extrema", 272, 20, (
                (0, False, 2560, 'f64', 'accuracy'),
                (1, False, 2048, 'u16', 'step_type'),
                (2, False, 2048, 'u16', 'algorithm'),
                (3, False, 2048, 'f64', 'start'),
                (4, False, 2560, 'f64', 'end'),
                (5, False, 133120, 'string', 'formula'),
                (11, True, 2304, 'i32', 'error'),
                (13, True, 2304, 'u32', 'ticks'),
                (14, True, 2304, 'array<f64>', 'minima'),
                (15, True, 2304, 'array<f64>', 'min_values'),
                (16, True, 2304, 'array<f64>', 'zeros'),
                (17, True, 2304, 'array<f64>', 'values'),
                (18, True, 2304, 'array<f64>', 'maxima'),
                (19, True, 2304, 'array<f64>', 'max_values'),
            )),
        (b'Curve Length.vi', None): (
            "math.formula.curve_length", 90, 7, (
                (0, False, 2560, 'f64', 'start'),
                (1, False, 2560, 'f64', 'end'),
                (2, False, 133120, 'string', 'formula'),
                (3, True, 2304, 'array<f64>', 'x_values'),
                (4, True, 2304, 'array<f64>', 'length'),
                (5, True, 2304, 'u32', 'ticks'),
                (6, True, 2304, 'i32', 'error'),
            )),
        (b'Differentiation.vi', None): (
            "math.formula.differentiation", 154, 9, (
                (0, True, 2304, 'u32', 'ticks'),
                (1, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64>', 'derivative'),
                (3, True, 2304, 'array<f64>', 'y_values'),
                (4, True, 2304, 'array<f64>', 'x_values'),
                (5, False, 68096, 'string', 'formula'),
                (6, False, 2560, 'f64', 'end'),
                (7, False, 2560, 'f64', 'start'),
                (8, False, 2560, 'u32', 'points'),
            )),
        (b'Integration.vi', None): (
            "math.formula.integration", 146, 8, (
                (0, True, 2304, 'u32', 'ticks'),
                (1, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64>', 'integral'),
                (3, True, 2304, 'array<f64>', 'y_values'),
                (4, True, 2304, 'array<f64>', 'x_values'),
                (5, False, 68096, 'string', 'formula'),
                (6, False, 2560, 'f64', 'end'),
                (7, False, 2560, 'f64', 'start'),
            )),
        (b'Limit.vi', None): (
            "math.formula.limit", 90, 7, (
                (0, False, 2560, 'f64', 'point'),
                (1, False, 2560, 'f64', 'delta'),
                (2, False, 68096, 'string', 'formula'),
                (3, True, 2304, 'f64', 'left_limit'),
                (4, True, 2304, 'f64', 'right_limit'),
                (5, True, 2304, 'u32', 'ticks'),
                (6, True, 2304, 'i32', 'error'),
            )),
        (b'Eval X-Y(t) Optimal Step.vi', None): (
            "math.formula.xy_optimal", 104, 9, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'y_values'),
                (3, True, 2304, 'array<f64>', 'x_values'),
                (4, False, 2560, 'u32', 'points'),
                (5, False, 68096, 'array<string>', 'formulas'),
                (6, False, 2560, 'f64', 'end'),
                (7, False, 2560, 'f64', 'start'),
                (8, False, 2048, 'f64', 'epsilon'),
            )),
        (b'Eval X-Y(a,t).vi', None): (
            "math.formula.xy_parameters", 104, 9, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'y_values'),
                (3, True, 2304, 'array<f64>', 'x_values'),
                (4, False, 2560, 'u32', 'points'),
                (5, False, 68096, 'array<string>', 'formulas'),
                (6, False, 133120, 'array<cluster<"name":string,"value":f64>>', 'parameters'),
                (7, False, 2560, 'f64', 'end'),
                (8, False, 2560, 'f64', 'start'),
            )),
        (b'Eval X-Y(t).vi', None): (
            "math.formula.xy", 96, 8, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'y_values'),
                (3, True, 2304, 'array<f64>', 'x_values'),
                (4, False, 68096, 'array<string>', 'formulas'),
                (5, False, 2560, 'f64', 'end'),
                (6, False, 2560, 'f64', 'start'),
                (7, False, 2560, 'u32', 'points'),
            )),
        (b'Eval y=f(a,x).vi', None): (
            "math.formula.y_parameters", 104, 9, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'y_values'),
                (3, True, 2304, 'array<f64>', 'x_values'),
                (4, False, 2560, 'u32', 'points'),
                (5, False, 68096, 'string', 'formula'),
                (6, False, 133120, 'array<cluster<"name":string,"value":f64>>', 'parameters'),
                (7, False, 2560, 'f64', 'end'),
                (8, False, 2560, 'f64', 'start'),
            )),
        (b'Eval y=f(x).vi', None): (
            "math.formula.y_parameters", 96, 8, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'y_values'),
                (3, True, 2304, 'array<f64>', 'x_values'),
                (4, False, 68096, 'string', 'formula'),
                (5, False, 2560, 'f64', 'end'),
                (6, False, 2560, 'f64', 'start'),
                (7, False, 2560, 'u32', 'points'),
            )),
        (b'Eval Polar to Rect Optimal Step.vi', None): (
            "math.formula.polar_optimal", 104, 9, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'y_values'),
                (3, True, 2304, 'array<f64>', 'x_values'),
                (4, False, 2560, 'u32', 'points'),
                (5, False, 133120, 'string', 'formula'),
                (6, False, 2560, 'f64', 'end'),
                (7, False, 2560, 'f64', 'start'),
                (8, False, 2560, 'f64', 'epsilon'),
            )),
        (b'Eval Polar to Rect.vi', None): (
            "math.formula.polar", 96, 8, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'y_values'),
                (3, True, 2304, 'array<f64>', 'x_values'),
                (4, False, 133120, 'string', 'formula'),
                (5, False, 2560, 'f64', 'end'),
                (6, False, 2560, 'f64', 'start'),
                (7, False, 2560, 'u32', 'points'),
            )),
        (b'Eval y=f(x) Optimal Step.vi', None): (
            "math.formula.y_optimal", 104, 9, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'y_values'),
                (3, True, 2304, 'array<f64>', 'x_values'),
                (4, False, 2560, 'u32', 'points'),
                (5, False, 68096, 'string', 'formula'),
                (6, False, 2560, 'f64', 'end'),
                (7, False, 2560, 'f64', 'start'),
                (8, False, 2048, 'f64', 'epsilon'),
            )),
    },
    (b'NI_Gmath.lvlib', b'gmath', b'DiscreteMath.llb'): {
        (b'Gcd.vi', None): (
            "math.discrete.gcd", 16, 3, (
                (0, True, 3329, 'i32', 'gcd'),
                (1, False, 2560, 'i32', 'y'),
                (2, False, 2560, 'i32', 'x'),
            )),
        (b'Permute.vi', None): (
            "math.discrete.permute", 16, 3, (
                (0, True, 2304, 'f64', 'result'),
                (1, False, 2048, 'u32', 'k'),
                (2, False, 2048, 'u32', 'n'),
            )),
    },
    (b'NI_Gmath.lvlib', b'gmath', b'SpecialFunctions.llb'): {
        (b'(Riemann) Zeta Function.vi', None): (
            "math.special.riemann_zeta", 40, 4, (
                (1, True, 2304, 'c64', 'value'),
                (3, False, 2560, 'c64', 'x'),
            )),
        (b'(Incomplete) Beta Function.vi', b'Beta Function.vi'): (
            "math.beta.complete", 120, 12, (
                (3, True, 2304, 'f64', 'value'),
                (10, False, 2048, 'f64', 'y'),
                (11, False, 2048, 'f64', 'x'),
            )),
        (b'(Incomplete) Gamma Function.vi', b'Gamma Function.vi'): (
            "math.gamma.complete", 120, 12, (
                (3, True, 2304, 'f64', 'value'),
                (11, False, 2048, 'f64', 'x'),
            )),
        (b'Airy Functions.vi', None): (
            "math.labview.airy_ai_bi", 96, 8, (
                (2, True, 2304, 'f64', 'bi'),
                (3, True, 2304, 'f64', 'ai'),
                (7, False, 2048, 'f64', 'x'),
            )),
        (b'Bessel Function Jv.vi', None): (
            "math.special.bessel_cyl_j", 40, 4, (
                (1, True, 2304, 'f64', 'value'),
                (2, False, 0, 'f64', 'v'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Bessel Function Yv.vi', None): (
            "math.special.bessel_cyl_y", 40, 4, (
                (1, True, 2304, 'f64', 'value'),
                (2, False, 0, 'f64', 'v'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Beta Function.vi', None): (
            "math.beta.complete", 120, 12, (
                (3, True, 2304, 'f64', 'value'),
                (10, False, 2048, 'f64', 'y'),
                (11, False, 2048, 'f64', 'x'),
            )),
        (b'Complementary Incomplete Gamma Function.vi', None): (
            "math.gamma.regularized_upper", 40, 4, (
                (1, True, 2304, 'f64', 'value'),
                (2, False, 2048, 'f64', 'a'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Complete Elliptic Integral E.vi', None): (
            "math.elliptic.second_kind.complete_e", 120, 12, (
                (3, True, 2304, 'f64', 'value'),
                (11, False, 2048, 'f64', 'k'),
            )),
        (b'Complete Elliptic Integral K.vi', None): (
            "math.elliptic.first_kind.complete_k", 120, 12, (
                (3, True, 2304, 'f64', 'value'),
                (11, False, 2048, 'f64', 'k'),
            )),
        (b'Cosine Integral.vi', None): (
            "math.special.exponential_integrals.ci", 40, 4, (
                (1, True, 2304, 'f64', 'result'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b"Dawson's Integral.vi", None): (
            "math.special.error_functions.dawson", 40, 4, (
                (1, True, 2304, 'f64', 'result'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Dilogarithm.vi', None): (
            "math.special.exponential_integrals.dilogarithm", 40, 4, (
                (1, True, 2304, 'f64', 'result'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Elliptic Integral of the 1st kind.vi', b'Complete Elliptic Integral K.vi'): (
            "math.elliptic.first_kind.complete_k", 120, 12, (
                (3, True, 2304, 'f64', 'value'),
                (11, False, 2048, 'f64', 'k'),
            )),
        (b'Elliptic Integral of the 2nd kind.vi', b'Complete Elliptic Integral E.vi'): (
            "math.elliptic.second_kind.complete_e", 120, 12, (
                (3, True, 2304, 'f64', 'value'),
                (11, False, 2048, 'f64', 'k'),
            )),
        (b'Error Function Complement.vi', None): (
            "math.special.error_functions.erfc", 40, 4, (
                (1, True, 2304, 'f64', 'result'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Error Function.vi', None): (
            "math.special.error_functions.erf", 40, 4, (
                (1, True, 2304, 'f64', 'result'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Exponential Integral.vi', None): (
            "math.special.exponential_integrals.expn", 40, 4, (
                (1, True, 2304, 'f64', 'result'),
                (2, False, 2048, 'i32', 'n'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Fresnel Integrals.vi', None): (
            "math.labview.fresnel", 40, 4, (
                (0, True, 2304, 'f64', 'sine_integral'),
                (1, True, 2304, 'f64', 'cosine_integral'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Gamma Function.vi', None): (
            "math.gamma.complete", 120, 12, (
                (3, True, 2304, 'f64', 'value'),
                (11, False, 2048, 'f64', 'x'),
            )),
        (b'Gauss Function.vi', None): (
            "math.hypergeometric.gauss", 96, 8, (
                (3, True, 2304, 'f64', 'value'),
                (4, False, 2048, 'f64', 'c'),
                (5, False, 2048, 'f64', 'b'),
                (6, False, 2048, 'f64', 'a'),
                (7, False, 2048, 'f64', 'x'),
            )),
        (b'Hyperbolic Cosine Integral.vi', None): (
            "math.special.exponential_integrals.chi", 40, 4, (
                (1, True, 2304, 'f64', 'result'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Hyperbolic Sine Integral.vi', None): (
            "math.special.exponential_integrals.shi", 40, 4, (
                (1, True, 2304, 'f64', 'result'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Incomplete Beta Function.vi', None): (
            "math.beta.regularized_lower", 120, 12, (
                (3, True, 2304, 'f64', 'value'),
                (9, False, 2048, 'f64', 'a'),
                (10, False, 2048, 'f64', 'y'),
                (11, False, 2048, 'f64', 'x'),
            )),
        (b'Incomplete Elliptic Integral E.vi', None): (
            "math.elliptic.second_kind.incomplete_e", 120, 12, (
                (3, True, 2304, 'f64', 'value'),
                (10, False, 2048, 'f64', 'a'),
                (11, False, 2048, 'f64', 'k'),
            )),
        (b'Incomplete Elliptic Integral F.vi', None): (
            "math.elliptic.first_kind.incomplete_f", 120, 12, (
                (3, True, 2304, 'f64', 'value'),
                (10, False, 2048, 'f64', 'a'),
                (11, False, 2048, 'f64', 'k'),
            )),
        (b'Incomplete Gamma Function.vi', None): (
            "math.gamma.regularized_lower", 120, 12, (
                (3, True, 2304, 'f64', 'value'),
                (10, False, 2048, 'f64', 'a'),
                (11, False, 2048, 'f64', 'x'),
            )),
        (b'Jacobian Elliptic Functions.vi', None): (
            "math.labview.jacobi_elliptic", 96, 8, (
                (0, True, 2304, 'f64', 'amplitude'),
                (1, True, 2304, 'f64', 'sn'),
                (2, True, 2304, 'f64', 'dn'),
                (3, True, 2304, 'f64', 'cn'),
                (6, False, 2048, 'f64', 'parameter'),
                (7, False, 2048, 'f64', 'argument'),
            )),
        (b'Kelvin Functions be.vi', None): (
            "math.labview.kelvin_be", 40, 4, (
                (1, True, 2304, 'c64', 'value'),
                (2, False, 2048, 'i32', 'n'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Kelvin Functions ke.vi', None): (
            "math.labview.kelvin_ke", 40, 4, (
                (1, True, 2304, 'c64', 'value'),
                (2, False, 2048, 'i32', 'n'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Kummer Function.vi', None): (
            "math.hypergeometric.kummer_m", 80, 6, (
                (2, True, 2304, 'f64', 'value'),
                (3, False, 2048, 'f64', 'b'),
                (4, False, 2048, 'f64', 'a'),
                (5, False, 2048, 'f64', 'x'),
            )),
        (b'Logarithm of Complete Gamma Function.vi', None): (
            "math.gamma.log_complete", 40, 4, (
                (1, True, 2304, 'f64', 'value'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Logarithm of Factorial.vi', None): (
            "math.gamma.log_factorial", 40, 4, (
                (1, True, 2304, 'f64', 'value'),
                (3, False, 2048, 'i32', 'n'),
            )),
        (b'Modified Bessel Function Iv.vi', None): (
            "math.special.bessel_mod_i", 40, 4, (
                (1, True, 2304, 'f64', 'value'),
                (2, False, 0, 'f64', 'v'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Modified Bessel Function Kn.vi', None): (
            "math.special.bessel_mod_k", 40, 4, (
                (1, True, 2304, 'f64', 'value'),
                (2, False, 0, 'i32', 'n'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Parabolic Cylinder Function.vi', None): (
            "math.special.elliptic_parabolic_functions.parabolic_cylinder", 40, 4, (
                (1, True, 2304, 'f64', 'value'),
                (2, False, 2048, 'f64', 'order'),
                (3, False, 2048, 'f64', 'argument'),
            )),
        (b'Psi (Digamma) Function.vi', None): (
            "math.gamma.digamma", 40, 4, (
                (1, True, 2304, 'f64', 'value'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Sine Integral.vi', None): (
            "math.special.exponential_integrals.si", 40, 4, (
                (1, True, 2304, 'f64', 'result'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Spherical Bessel Function jn.vi', None): (
            "math.special.bessel_sph_j", 40, 4, (
                (1, True, 2304, 'f64', 'value'),
                (2, False, 2048, 'i32', 'n'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Spherical Bessel Function yn.vi', None): (
            "math.special.bessel_sph_y", 40, 4, (
                (1, True, 2304, 'f64', 'value'),
                (2, False, 2048, 'i32', 'n'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b"Stirling's Formula.vi", None): (
            "math.gamma.stirling_leading", 40, 4, (
                (1, True, 2304, 'f64', 'value'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Struve Function.vi', None): (
            "math.special.struve_h", 40, 4, (
                (1, True, 2304, 'f64', 'value'),
                (2, False, 2048, 'f64', 'v'),
                (3, False, 2048, 'f64', 'x'),
            )),
        (b'Tricomi Function.vi', None): (
            "math.hypergeometric.tricomi_u", 80, 6, (
                (2, True, 2304, 'f64', 'value'),
                (3, False, 2048, 'f64', 'b'),
                (4, False, 2048, 'f64', 'a'),
                (5, False, 2048, 'f64', 'x'),
            )),
    },
    (b'NI_Gmath.lvlib', b'gmath', b'function.llb'): {
        (b'Binomial Coefficient.vi', None): (
            "math.labview.binomial", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'coefficient'),
                (2, False, 2560, 'u32', 'k'),
                (3, False, 2048, 'u32', 'n'),
            )),
        (b'Continued Fraction.vi', None): (
            "math.labview.continued_fraction", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'result'),
                (2, False, 133120, 'array<f64>', 'B'),
                (3, False, 133120, 'array<f64>', 'A'),
            )),
        (b'Spike Function.vi', None): (
            "math.gating.spike", 8, 2, (
                (0, True, 2304, 'f64', 'result'),
                (1, False, 2048, 'f64', 'x'),
            )),
        (b'Square Function.vi', None): (
            "math.gating.square", 8, 2, (
                (0, True, 2304, 'f64', 'result'),
                (1, False, 2560, 'f64', 'x'),
            )),
        (b'Step Function.vi', None): (
            "math.gating.step", 8, 2, (
                (0, True, 2304, 'f64', 'result'),
                (1, False, 2048, 'f64', 'x'),
            )),
    },
    (b'NI_Gmath.lvlib', b'gmath', b'interp.llb'): {
        (b'Create Mesh Grid (2D) (x,y arrays).vi', None): (
            "math.interpolation.create_mesh_grid_2d", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64,rank=2>', 'y'),
                (3, True, 2304, 'array<f64,rank=2>', 'x'),
                (10, False, 68096, 'array<f64>', 'y_domain'),
                (11, False, 133120, 'array<f64>', 'x_domain'),
            )),
        (b'Create Mesh Grid (2D).vi', b'Create Mesh Grid (2D) (x,y arrays).vi'): (
            "math.interpolation.create_mesh_grid_2d", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64,rank=2>', 'y'),
                (3, True, 2304, 'array<f64,rank=2>', 'x'),
                (10, False, 68096, 'array<f64>', 'y_domain'),
                (11, False, 133120, 'array<f64>', 'x_domain'),
            )),
        (b'Interpolate 1D.vi', None): (
            "math.interpolation.interpolate_1d", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'array<f64>', 'xi_used'),
                (3, True, 2304, 'array<f64>', 'yi'),
                (6, False, 2560, 'i32', 'ntimes'),
                (7, False, 2560, 'i32', 'method'),
                (8, False, 2560, 'bool', 'x_is_monotonic'),
                (9, False, 68096, 'array<f64>', 'xi'),
                (10, False, 68096, 'array<f64>', 'x'),
                (11, False, 68096, 'array<f64>', 'y'),
            )),
        (b'Interpolate 2D (1d X,Y).vi', None): (
            "math.interpolation.interpolate_2d", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'array<f64,rank=2>', 'yi_used'),
                (2, True, 2304, 'array<f64,rank=2>', 'xi_used'),
                (3, True, 3339, 'array<f64,rank=2>', 'zi'),
                (4, False, 2560, 'i32', 'ntimes'),
                (6, False, 133120, 'array<f64,rank=2>', 'yi'),
                (7, False, 2048, 'i32', 'method'),
                (8, False, 133120, 'array<f64,rank=2>', 'xi'),
                (9, False, 2048, 'array<f64>', 'y'),
                (10, False, 2048, 'array<f64>', 'x'),
                (11, False, 68096, 'array<f64,rank=2>', 'z'),
            )),
        (b'Search Ordered Table.vi', None): (
            "math.interpolation.search_ordered_table", 120, 12, (
                (3, True, 3338, 'f64', 'fractional_index'),
                (9, False, 2048, 'i32', 'starting_index'),
                (10, False, 2560, 'f64', 'x_value'),
                (11, False, 133120, 'array<f64>', 'ordered_x_array'),
            )),
    },
    (b'NI_Gmath.lvlib', b'gmath', b'ode.llb'): {
        (b'ODE Linear System Numeric.vi', None): (
            "math.ode.linear_system_numeric", 144, 8, (
                (0, False, 133120, 'array<f64>', 'initial_values'),
                (1, False, 2560, 'array<f64,rank=2>', 'matrix'),
                (2, False, 2560, 'u32', 'points'),
                (3, False, 2560, 'f64', 'time_start'),
                (4, False, 2560, 'f64', 'time_end'),
                (5, True, 2304, 'array<f64>', 'times'),
                (6, True, 2304, 'array<f64,rank=2>', 'values'),
                (7, True, 2304, 'i32', 'error'),
            )),
        (b'ODE Linear System Symbolic.vi', None): (
            "math.ode.linear_system_symbolic", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'string', 'formula'),
                (2, False, 133120, 'array<f64>', 'initial_values'),
                (3, False, 2560, 'array<f64,rank=2>', 'matrix'),
            )),
        (b'ODE Linear nth Order Numeric.vi', None): (
            "math.ode.linear_nth_numeric", 144, 8, (
                (0, False, 133120, 'array<f64>', 'initial_values'),
                (1, False, 68096, 'array<f64>', 'coefficients'),
                (2, False, 2560, 'u32', 'points'),
                (3, False, 2560, 'f64', 'time_start'),
                (4, False, 2560, 'f64', 'time_end'),
                (5, True, 2304, 'array<f64>', 'times'),
                (6, True, 2304, 'array<f64>', 'values'),
                (7, True, 2304, 'i32', 'error'),
            )),
        (b'ODE Linear nth Order Symbolic.vi', None): (
            "math.ode.linear_nth_symbolic", 40, 4, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'string', 'formula'),
                (2, False, 133120, 'array<f64>', 'initial_values'),
                (3, False, 68096, 'array<f64>', 'coefficients'),
            )),
    },
    (b'NI_Gmath.lvlib', b'gmath', b'opti.llb'): {
        (b'Chebyshev Approximation.vi', None): (
            "math.optimization.chebyshev", 104, 9, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'array<f64>', 'y'),
                (2, True, 2304, 'array<f64>', 'x'),
                (3, True, 2304, 'array<f64>', 'coefficients'),
                (4, False, 2560, 'u32', 'points'),
                (5, False, 68096, 'string', 'formula'),
                (6, False, 2560, 'u32', 'order'),
                (7, False, 2560, 'f64', 'end'),
                (8, False, 2048, 'f64', 'start'),
            )),
        (b'Conjugate Gradient nD.vi', None): (
            "math.optimization.cg_nd", 112, 10, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'f64', 'cost'),
                (3, True, 3335, 'array<f64>', 'minimum'),
                (4, False, 68096, 'string', 'formula'),
                (5, False, 2560, 'f64', 'accuracy'),
                (6, False, 133120, 'array<string>', 'variables'),
                (7, False, 68096, 'array<f64>', 'start'),
                (8, False, 2560, 'u16', 'line_minimization'),
                (9, False, 2560, 'u16', 'gradient_method'),
            )),
        (b'Downhill Simplex nD.vi', None): (
            "math.optimization.simplex_nd", 96, 8, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'f64', 'cost'),
                (3, True, 2304, 'array<f64>', 'minimum'),
                (4, False, 68096, 'string', 'formula'),
                (5, False, 133120, 'array<string>', 'variables'),
                (6, False, 133120, 'array<f64>', 'start'),
                (7, False, 2048, 'f64', 'accuracy'),
            )),
        (b'Find All Minima 1D.vi', None): (
            "math.optimization.minima_1d", 112, 10, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'array<f64>', 'costs'),
                (3, True, 2304, 'array<f64>', 'minima'),
                (4, False, 133120, 'string', 'formula'),
                (5, False, 2560, 'f64', 'accuracy'),
                (6, False, 2560, 'f64', 'end'),
                (7, False, 2048, 'f64', 'start'),
                (8, False, 2048, 'u16', 'algorithm'),
                (9, False, 2048, 'u16', 'step_type'),
            )),
        (b'Find All Minima nD.vi', None): (
            "math.optimization.minima_nd", 264, 16, (
                (0, False, 2560, 'u16', 'gradient_method'),
                (1, False, 2560, 'u16', 'algorithm'),
                (2, False, 2560, 'f64', 'accuracy'),
                (4, True, 2304, 'array<f64,rank=2>', 'minima'),
                (5, False, 2560, 'u16', 'line_minimization'),
                (6, True, 2304, 'array<f64>', 'costs'),
                (7, False, 2560, 'i32', 'trials'),
                (8, True, 2304, 'u32', 'ticks'),
                (9, False, 133120, 'array<f64>', 'start'),
                (10, True, 2304, 'i32', 'error'),
                (11, False, 133120, 'array<f64>', 'end'),
                (12, False, 133120, 'array<string>', 'variables'),
                (13, False, 133120, 'string', 'formula'),
            )),
        (b'Linear Programming Simplex Method.vi', None): (
            "math.optimization.lp", 90, 7, (
                (0, False, 133120, 'array<f64>', 'c'),
                (1, False, 133120, 'array<f64,rank=2>', 'm'),
                (2, False, 68096, 'array<f64>', 'b'),
                (3, True, 2304, 'f64', 'maximum'),
                (4, True, 2304, 'array<f64>', 'solution'),
                (5, True, 2304, 'u32', 'ticks'),
                (6, True, 2304, 'i32', 'error'),
            )),
        (b'Brent with Derivatives 1D.vi', None): (
            "math.optimization.brent", 104, 9, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'f64', 'cost'),
                (3, True, 2304, 'f64', 'minimum'),
                (4, False, 2048, 'f64', 'accuracy'),
                (5, False, 68096, 'string', 'formula'),
                (6, False, 2048, 'f64', 'c'),
                (7, False, 2048, 'f64', 'b'),
                (8, False, 2048, 'f64', 'a'),
            )),
        (b'Fitting on a Sphere.vi', None): (
            "math.fitting.fitting_on_sphere", 80, 6, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'f64', 'radius'),
                (2, True, 2304, 'array<f64>', 'center'),
                (3, False, 68096, 'array<f64>', 'z'),
                (4, False, 68096, 'array<f64>', 'y'),
                (5, False, 68096, 'array<f64>', 'x'),
            )),
        (b'Golden Section 1D.vi', None): (
            "math.optimization.golden", 104, 9, (
                (0, True, 2304, 'i32', 'error'),
                (1, True, 2304, 'u32', 'ticks'),
                (2, True, 2304, 'f64', 'cost'),
                (3, True, 2304, 'f64', 'minimum'),
                (4, False, 2048, 'f64', 'accuracy'),
                (5, False, 68096, 'string', 'formula'),
                (6, False, 2048, 'f64', 'c'),
                (7, False, 2048, 'f64', 'b'),
                (8, False, 2048, 'f64', 'a'),
            )),
    },
    (b'NI_Gmath.lvlib', b'gmath', b'statdist.llb'): {
        (b"Correlation Coefficient (Kendall's Tau).vi", None): (
            "math.statistics.kendall", 120, 12, (
                (2, True, 2304, 'f64', 'r_squared'),
                (3, True, 2304, 'f64', 'r'),
                (10, False, 133120, 'array<f64>', 'y'),
                (11, False, 133120, 'array<f64>', 'x'),
            )),
        (b'Correlation Coefficient (Spearman).vi', None): (
            "math.statistics.spearman", 120, 12, (
                (2, True, 2304, 'f64', 'r_squared'),
                (3, True, 2304, 'f64', 'r'),
                (10, False, 133120, 'array<f64>', 'y'),
                (11, False, 133120, 'array<f64>', 'x'),
            )),
        (b'Correlation Coefficient.vi', None): (
            "math.statistics.pearson", 120, 12, (
                (2, True, 2304, 'f64', 'r_squared'),
                (3, True, 2304, 'f64', 'r'),
                (10, False, 133120, 'array<f64>', 'y'),
                (11, False, 133120, 'array<f64>', 'x'),
            )),
        (b'Covariance Matrix.vi', None): (
            "math.statistics.covariance_matrix", 120, 12, (
                (2, True, 2304, 'array<f64>', 'means'),
                (3, True, 2304, 'array<f64,rank=2>', 'covariance'),
                (11, False, 133632, 'array<f64,rank=2>', 'x'),
            )),
        (b'Measures of Spread.vi', None): (
            "math.statistics.measures_of_spread", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'f64', 'spread'),
                (10, False, 2048, 'i32', 'type'),
                (11, False, 68096, 'array<f64>', 'x'),
            )),
        (b'Percentiles.vi', b'st_Percentiles (scalar).vi'): (
            "math.statistics.percentiles", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'f64', 'percentile'),
                (10, False, 2560, 'f64', 'p'),
                (11, False, 133632, 'array<f64>', 'x'),
            )),
        (b'Rank Transformation.vi', None): (
            "math.statistics.hypothesis.rank_transformation", 120, 12, (
                (1, True, 2304, 'f64', 't_sum'),
                (3, True, 3339, 'array<f64>', 'ranks'),
                (11, False, 133632, 'array<f64>', 'x'),
            )),
        (b'Sign Test (median).vi', None): (
            "math.statistics.hypothesis.sign_test", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'f64', 'p_value'),
                (3, True, 2304, 'bool', 'reject'),
                (6, False, 2048, 'i32', 'alternative'),
                (9, False, 2048, 'f64', 'alpha'),
                (10, False, 2048, 'f64', 'median0'),
                (11, False, 133120, 'array<f64>', 'x'),
            )),
        (b'Sign Test.vi', b'Sign Test (median).vi'): (
            "math.statistics.hypothesis.sign_test", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'f64', 'p_value'),
                (3, True, 2304, 'bool', 'reject'),
                (6, False, 2048, 'i32', 'alternative'),
                (9, False, 2048, 'f64', 'alpha'),
                (10, False, 2048, 'f64', 'median0'),
                (11, False, 133120, 'array<f64>', 'x'),
            )),
        (b'Wilcoxon Signed Rank Test.vi', b'Wilcoxon Signed-Rank Test (mean).vi'): (
            "math.statistics.hypothesis.wilcoxon", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'f64', 'p_value'),
                (3, True, 2304, 'bool', 'reject'),
                (6, False, 2048, 'i32', 'alternative'),
                (9, False, 2048, 'f64', 'alpha'),
                (10, False, 2048, 'f64', 'mean0'),
                (11, False, 133632, 'array<f64>', 'x'),
            )),
        (b'Wilcoxon Signed-Rank Test (mean).vi', None): (
            "math.statistics.hypothesis.wilcoxon", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (2, True, 2304, 'f64', 'p_value'),
                (3, True, 2304, 'bool', 'reject'),
                (6, False, 2048, 'i32', 'alternative'),
                (9, False, 2048, 'f64', 'alpha'),
                (10, False, 2048, 'f64', 'mean0'),
                (11, False, 133632, 'array<f64>', 'x'),
            )),
        (b'st_Percentiles (scalar).vi', None): (
            "math.statistics.percentiles", 120, 12, (
                (0, True, 2304, 'i32', 'error'),
                (3, True, 2304, 'f64', 'percentile'),
                (10, False, 2560, 'f64', 'p'),
                (11, False, 133632, 'array<f64>', 'x'),
            )),
    },
}
# NI distribution members are identified by their qualified vi.lib dependency.
# Each variant has its own typed ports. Never rely on the default distribution.
_DISTRIBUTIONS = {
    b'Bernoulli Random.vi': (
        "math.statistics.probability.discrete_random", "labview_bernoulli", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<u32>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'f64', 'p'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Beta Random.vi': (
        "math.statistics.probability.continuous_random", "labview_beta", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Binomial Random.vi': (
        "math.statistics.probability.discrete_random", "labview_binomial", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<u32>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'f64', 'p'),
            (10, False, 2048, 'i32', 'n'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Cauchy Random.vi': (
        "math.statistics.probability.continuous_random", "labview_cauchy", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2560, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2560, 'i32', 'samples'),
        )),
    b'Chi-Squared (Non-Central) Random.vi': (
        "math.statistics.probability.continuous_random", "labview_noncentral_chi_squared", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2560, 'f64', 'd'),
            (10, False, 2048, 'i32', 'k'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Chi-Squared Random.vi': (
        "math.statistics.probability.continuous_random", "labview_chi_squared", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (10, False, 2048, 'i32', 'k'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Exp Random.vi': (
        "math.statistics.probability.continuous_random", "labview_exponential", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2560, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2560, 'i32', 'samples'),
        )),
    b'Extreme Value Random.vi': (
        "math.statistics.probability.continuous_random", "labview_extreme_value", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2560, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2560, 'i32', 'samples'),
        )),
    b'F Random.vi': (
        "math.statistics.probability.continuous_random", "labview_f", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2560, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'i32', 'k2'),
            (10, False, 2048, 'i32', 'k1'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Gamma Random.vi': (
        "math.statistics.probability.continuous_random", "labview_gamma", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'f64', 'c'),
            (10, False, 2048, 'f64', 'b'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Geometric Random.vi': (
        "math.statistics.probability.discrete_random", "labview_geometric", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<i32>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (10, False, 2048, 'f64', 'p'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Hypergeometric Random.vi': (
        "math.statistics.probability.discrete_random", "labview_hypergeometric", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<i32>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (8, False, 2048, 'i32', 'n'),
            (9, False, 2048, 'i32', 'k'),
            (10, False, 2048, 'i32', 'm'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Laplace Random.vi': (
        "math.statistics.probability.continuous_random", "labview_laplace", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Logistic Random.vi': (
        "math.statistics.probability.continuous_random", "labview_logistic", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2560, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2560, 'i32', 'samples'),
        )),
    b'Lognormal Random.vi': (
        "math.statistics.probability.continuous_random", "labview_lognormal", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2560, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'f64', 'c'),
            (10, False, 2560, 'f64', 'b'),
            (11, False, 2560, 'i32', 'samples'),
        )),
    b'Neg Binomial Random.vi': (
        "math.statistics.probability.discrete_random", "labview_negative_binomial", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<i32>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'f64', 'p'),
            (10, False, 2048, 'f64', 'successes'),
            (11, False, 2560, 'i32', 'samples'),
        )),
    b'Normal Random.vi': (
        "math.statistics.probability.continuous_random", "labview_normal", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'f64', 'std'),
            (10, False, 2048, 'f64', 'mean'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Pareto Random.vi': (
        "math.statistics.probability.continuous_random", "labview_pareto", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2560, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2560, 'f64', 'c'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2560, 'i32', 'samples'),
        )),
    b'Poisson Random.vi': (
        "math.statistics.probability.discrete_random", "labview_poisson", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<i32>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (10, False, 2560, 'f64', 'lambda'),
            (11, False, 2560, 'i32', 'samples'),
        )),
    b'Random Permutation.vi': (
        "math.statistics.probability.discrete_random", "labview_permutation", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<i32>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (10, False, 0, 'i32', 'start'),
            (11, False, 2048, 'u32', 'n'),
        )),
    b'Rayleigh Random.vi': (
        "math.statistics.probability.continuous_random", "labview_rayleigh", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (10, False, 2048, 'f64', 'b'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Student t Random.vi': (
        "math.statistics.probability.continuous_random", "labview_student_t", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2560, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (10, False, 2048, 'i32', 'k'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Triangular Random.vi': (
        "math.statistics.probability.continuous_random", "labview_triangular", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (8, False, 2048, 'f64', 'xmax'),
            (9, False, 2048, 'f64', 'xmode'),
            (10, False, 2048, 'f64', 'xmin'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Uniform (Discrete) Random.vi': (
        "math.statistics.probability.discrete_random", "labview_uniform_discrete", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<i32>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (10, False, 2048, 'i32', 'n'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Uniform Random.vi': (
        "math.statistics.probability.continuous_random", "labview_uniform", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2048, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2048, 'f64', 'xmax'),
            (10, False, 2048, 'f64', 'xmin'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    b'Weibull Random.vi': (
        "math.statistics.probability.continuous_random", "labview_weibull", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'data'),
            (6, False, 2560, 'i32', 'seed'),
            (7, False, 2560, 'bool', 'reset'),
            (9, False, 2560, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2560, 'i32', 'samples'),
        )),
    b'Bernoulli CDF.vi': (
        "math.statistics.probability.discrete_cdf", "bernoulli", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (9, False, 2560, 'f64', 'p'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Bernoulli Inverse CDF.vi': (
        "math.statistics.probability.discrete_inverse_cdf", "bernoulli", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'i32', 'quantile'),
            (9, False, 2560, 'f64', 'p'),
            (11, False, 2048, 'f64', 'probability'),
        )),
    b'Bernoulli Moments.vi': (
        "math.statistics.probability.discrete_moments", "bernoulli", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 3337, 'f64', 'mean'),
            (9, False, 2560, 'f64', 'p'),
        )),
    b'Bernoulli PF.vi': (
        "math.statistics.probability.discrete_pf", "bernoulli", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'f64', 'pf'),
            (9, False, 2560, 'f64', 'p'),
            (11, False, 2048, 'i32', 'x'),
        )),
    b'Beta CDF.vi': (
        "math.statistics.probability.continuous_cdf", "beta", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Beta Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "beta", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'quantile'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Beta Moments.vi': (
        "math.statistics.probability.continuous_moments", "beta", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 3338, 'f64', 'mean'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
        )),
    b'Beta PDF.vi': (
        "math.statistics.probability.continuous_pdf", "beta", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Binomial CDF.vi': (
        "math.statistics.probability.discrete_cdf", "binomial", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (9, False, 2560, 'f64', 'p'),
            (10, False, 2048, 'i32', 'n'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Binomial Inverse CDF.vi': (
        "math.statistics.probability.discrete_inverse_cdf", "binomial", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'i32', 'quantile'),
            (9, False, 2048, 'f64', 'p'),
            (10, False, 2048, 'i32', 'n'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Binomial Moments.vi': (
        "math.statistics.probability.discrete_moments", "binomial", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 3337, 'f64', 'mean'),
            (9, False, 2560, 'f64', 'p'),
            (10, False, 2048, 'i32', 'n'),
        )),
    b'Binomial PF.vi': (
        "math.statistics.probability.discrete_pf", "binomial", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pf'),
            (9, False, 2048, 'f64', 'p'),
            (10, False, 2048, 'i32', 'n'),
            (11, False, 2048, 'i32', 'x'),
        )),
    b'Cauchy CDF.vi': (
        "math.statistics.probability.continuous_cdf", "cauchy", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'f64', 'cdf'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Cauchy Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "cauchy", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'f64', 'quantile'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Cauchy PDF.vi': (
        "math.statistics.probability.continuous_pdf", "cauchy", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'f64', 'pdf'),
            (9, False, 2560, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Chi-Squared (Non-Central) CDF.vi': (
        "math.statistics.probability.continuous_cdf", "noncentral_chi_squared", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (9, False, 2560, 'f64', 'd'),
            (10, False, 2048, 'i32', 'k'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Chi-Squared (Non-Central) Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "noncentral_chi_squared", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'quantile'),
            (9, False, 2048, 'f64', 'd'),
            (10, False, 2048, 'i32', 'k'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Chi-Squared (Non-Central) Moments.vi': (
        "math.statistics.probability.continuous_moments", "noncentral_chi_squared", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (9, False, 2048, 'f64', 'd'),
            (10, False, 2048, 'i32', 'k'),
        )),
    b'Chi-Squared (Non-Central) PDF.vi': (
        "math.statistics.probability.continuous_pdf", "noncentral_chi_squared", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (9, False, 2048, 'f64', 'd'),
            (10, False, 2048, 'i32', 'k'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Chi-Squared CDF.vi': (
        "math.statistics.probability.continuous_cdf", "chi_squared", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (10, False, 2048, 'i32', 'k'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Chi-Squared Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "chi_squared", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'quantile'),
            (10, False, 2048, 'i32', 'k'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Chi-Squared Moments.vi': (
        "math.statistics.probability.continuous_moments", "chi_squared", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (10, False, 2048, 'i32', 'k'),
        )),
    b'Chi-Squared PDF.vi': (
        "math.statistics.probability.continuous_pdf", "chi_squared", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (10, False, 2048, 'i32', 'k'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Exp CDF.vi': (
        "math.statistics.probability.continuous_cdf", "exponential", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'f64', 'cdf'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Exp Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "exponential", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'f64', 'quantile'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Exp Moments.vi': (
        "math.statistics.probability.continuous_moments", "exponential", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 3337, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (9, False, 2560, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
        )),
    b'Exp PDF.vi': (
        "math.statistics.probability.continuous_pdf", "exponential", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Extreme Value CDF.vi': (
        "math.statistics.probability.continuous_cdf", "extreme_value", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'f64', 'cdf'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Extreme Value Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "extreme_value", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'f64', 'quantile'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Extreme Value Moments.vi': (
        "math.statistics.probability.continuous_moments", "extreme_value", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 3338, 'f64', 'mean'),
            (9, False, 2560, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
        )),
    b'Extreme Value PDF.vi': (
        "math.statistics.probability.continuous_pdf", "extreme_value", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'f64', 'pdf'),
            (9, False, 2560, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'F CDF.vi': (
        "math.statistics.probability.continuous_cdf", "f", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (9, False, 2048, 'i32', 'k2'),
            (10, False, 2048, 'i32', 'k1'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'F Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "f", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'quantile'),
            (9, False, 2048, 'i32', 'k2'),
            (10, False, 2048, 'i32', 'k1'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'F Moments.vi': (
        "math.statistics.probability.continuous_moments", "f", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (9, False, 2048, 'i32', 'k2'),
            (10, False, 2048, 'i32', 'k1'),
        )),
    b'F PDF.vi': (
        "math.statistics.probability.continuous_pdf", "f", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (9, False, 2048, 'i32', 'k2'),
            (10, False, 2048, 'i32', 'k1'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Gamma CDF.vi': (
        "math.statistics.probability.continuous_cdf", "gamma", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'c'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Gamma Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "gamma", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'quantile'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'c'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Gamma Moments.vi': (
        "math.statistics.probability.continuous_moments", "gamma", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'c'),
        )),
    b'Gamma PDF.vi': (
        "math.statistics.probability.continuous_pdf", "gamma", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'c'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Geometric CDF.vi': (
        "math.statistics.probability.discrete_cdf", "geometric", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'f64', 'cdf'),
            (10, False, 2560, 'f64', 'p'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Geometric Inverse CDF.vi': (
        "math.statistics.probability.discrete_inverse_cdf", "geometric", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'i32', 'quantile'),
            (10, False, 2560, 'f64', 'p'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Geometric Moments.vi': (
        "math.statistics.probability.discrete_moments", "geometric", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (10, False, 2048, 'f64', 'p'),
        )),
    b'Geometric PF.vi': (
        "math.statistics.probability.discrete_pf", "geometric", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pf'),
            (10, False, 2048, 'f64', 'p'),
            (11, False, 2048, 'i32', 'x'),
        )),
    b'Hypergeometric CDF.vi': (
        "math.statistics.probability.discrete_cdf", "hypergeometric", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (8, False, 2048, 'i32', 'n'),
            (9, False, 2048, 'i32', 'k'),
            (10, False, 2048, 'i32', 'm'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Hypergeometric Inverse CDF.vi': (
        "math.statistics.probability.discrete_inverse_cdf", "hypergeometric", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'i32', 'quantile'),
            (8, False, 2048, 'i32', 'n'),
            (9, False, 2048, 'i32', 'k'),
            (10, False, 2048, 'i32', 'm'),
            (11, False, 2048, 'f64', 'probability'),
        )),
    b'Hypergeometric Moments.vi': (
        "math.statistics.probability.discrete_moments", "hypergeometric", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (8, False, 2048, 'i32', 'n'),
            (9, False, 2048, 'i32', 'k'),
            (10, False, 2560, 'i32', 'm'),
        )),
    b'Hypergeometric PF.vi': (
        "math.statistics.probability.discrete_pf", "hypergeometric", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pf'),
            (8, False, 2048, 'i32', 'n'),
            (9, False, 2048, 'i32', 'k'),
            (10, False, 2048, 'i32', 'm'),
            (11, False, 2048, 'i32', 'x'),
        )),
    b'Laplace CDF.vi': (
        "math.statistics.probability.continuous_cdf", "laplace", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'f64', 'cdf'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Laplace Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "laplace", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'f64', 'quantile'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Laplace Moments.vi': (
        "math.statistics.probability.continuous_moments", "laplace", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 3338, 'f64', 'mean'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
        )),
    b'Laplace PDF.vi': (
        "math.statistics.probability.continuous_pdf", "laplace", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'f64', 'pdf'),
            (9, False, 2560, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Logistic CDF.vi': (
        "math.statistics.probability.continuous_cdf", "logistic", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'f64', 'cdf'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Logistic Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "logistic", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'f64', 'quantile'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Logistic Moments.vi': (
        "math.statistics.probability.continuous_moments", "logistic", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 3338, 'f64', 'mean'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
        )),
    b'Logistic PDF.vi': (
        "math.statistics.probability.continuous_pdf", "logistic", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'f64', 'pdf'),
            (9, False, 2560, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Lognormal CDF.vi': (
        "math.statistics.probability.continuous_cdf", "lognormal", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (9, False, 2048, 'f64', 'c'),
            (10, False, 2560, 'f64', 'b'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Lognormal Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "lognormal", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'quantile'),
            (9, False, 2560, 'f64', 'c'),
            (10, False, 2560, 'f64', 'b'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Lognormal Moments.vi': (
        "math.statistics.probability.continuous_moments", "lognormal", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 3338, 'f64', 'mean'),
            (9, False, 2560, 'f64', 'c'),
            (10, False, 2560, 'f64', 'b'),
        )),
    b'Lognormal PDF.vi': (
        "math.statistics.probability.continuous_pdf", "lognormal", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (9, False, 2048, 'f64', 'c'),
            (10, False, 2048, 'f64', 'b'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Neg Binomial CDF.vi': (
        "math.statistics.probability.discrete_cdf", "negative_binomial", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (9, False, 2048, 'f64', 'p'),
            (10, False, 2560, 'f64', 'successes'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Neg Binomial Inverse CDF.vi': (
        "math.statistics.probability.discrete_inverse_cdf", "negative_binomial", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'i32', 'quantile'),
            (9, False, 2048, 'f64', 'p'),
            (10, False, 2048, 'f64', 'successes'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Neg Binomial Moments.vi': (
        "math.statistics.probability.discrete_moments", "negative_binomial", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (9, False, 2048, 'f64', 'p'),
            (10, False, 2048, 'f64', 'successes'),
        )),
    b'Neg Binomial PF.vi': (
        "math.statistics.probability.discrete_pf", "negative_binomial", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pf'),
            (9, False, 2048, 'f64', 'p'),
            (10, False, 2560, 'f64', 'successes'),
            (11, False, 2048, 'i32', 'x'),
        )),
    b'Normal CDF.vi': (
        "math.statistics.probability.continuous_cdf", "normal", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (9, False, 2048, 'f64', 'std'),
            (10, False, 2048, 'f64', 'mean'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Normal Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "normal", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'quantile'),
            (9, False, 2560, 'f64', 'std'),
            (10, False, 2048, 'f64', 'mean'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Normal PDF.vi': (
        "math.statistics.probability.continuous_pdf", "normal", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (9, False, 2048, 'f64', 'std'),
            (10, False, 2048, 'f64', 'mean'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Pareto CDF.vi': (
        "math.statistics.probability.continuous_cdf", "pareto", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'f64', 'cdf'),
            (9, False, 2560, 'f64', 'c'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Pareto Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "pareto", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'f64', 'quantile'),
            (9, False, 2560, 'f64', 'c'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Pareto Moments.vi': (
        "math.statistics.probability.continuous_moments", "pareto", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (9, False, 2048, 'f64', 'c'),
            (10, False, 2048, 'f64', 'a'),
        )),
    b'Pareto PDF.vi': (
        "math.statistics.probability.continuous_pdf", "pareto", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (9, False, 2048, 'f64', 'c'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Poisson CDF.vi': (
        "math.statistics.probability.discrete_cdf", "poisson", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (10, False, 2560, 'f64', 'lambda'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Poisson Inverse CDF.vi': (
        "math.statistics.probability.discrete_inverse_cdf", "poisson", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'i32', 'quantile'),
            (10, False, 2048, 'f64', 'lambda'),
            (11, False, 2048, 'f64', 'probability'),
        )),
    b'Poisson Moments.vi': (
        "math.statistics.probability.discrete_moments", "poisson", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 3338, 'f64', 'variance'),
            (3, True, 3338, 'f64', 'mean'),
            (10, False, 2560, 'f64', 'lambda'),
        )),
    b'Poisson PF.vi': (
        "math.statistics.probability.discrete_pf", "poisson", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pf'),
            (10, False, 2560, 'f64', 'lambda'),
            (11, False, 2048, 'i32', 'x'),
        )),
    b'Rayleigh CDF.vi': (
        "math.statistics.probability.continuous_cdf", "rayleigh", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'f64', 'cdf'),
            (10, False, 2560, 'f64', 'b'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Rayleigh Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "rayleigh", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'quantile'),
            (10, False, 2048, 'f64', 'b'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Rayleigh Moments.vi': (
        "math.statistics.probability.continuous_moments", "rayleigh", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (10, False, 2048, 'f64', 'b'),
        )),
    b'Rayleigh PDF.vi': (
        "math.statistics.probability.continuous_pdf", "rayleigh", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (10, False, 2560, 'f64', 'b'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Student t CDF.vi': (
        "math.statistics.probability.continuous_cdf", "student_t", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'sf'),
            (3, True, 2304, 'f64', 'cdf'),
            (10, False, 2048, 'i32', 'k'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Student t Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "student_t", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'quantile'),
            (10, False, 2048, 'i32', 'k'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Student t Moments.vi': (
        "math.statistics.probability.continuous_moments", "student_t", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (10, False, 2048, 'i32', 'k'),
        )),
    b'Student t PDF.vi': (
        "math.statistics.probability.continuous_pdf", "student_t", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (10, False, 2048, 'i32', 'k'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Triangular CDF.vi': (
        "math.statistics.probability.continuous_cdf", "triangular", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (8, False, 2048, 'f64', 'xmax'),
            (9, False, 2560, 'f64', 'xmode'),
            (10, False, 2048, 'f64', 'xmin'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Triangular Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "triangular", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'f64', 'quantile'),
            (8, False, 2560, 'f64', 'xmax'),
            (9, False, 2560, 'f64', 'xmode'),
            (10, False, 2560, 'f64', 'xmin'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Triangular Moments.vi': (
        "math.statistics.probability.continuous_moments", "triangular", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (8, False, 2560, 'f64', 'xmax'),
            (9, False, 2560, 'f64', 'xmode'),
            (10, False, 2048, 'f64', 'xmin'),
        )),
    b'Triangular PDF.vi': (
        "math.statistics.probability.continuous_pdf", "triangular", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (8, False, 2048, 'f64', 'xmax'),
            (9, False, 2560, 'f64', 'xmode'),
            (10, False, 2048, 'f64', 'xmin'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Uniform (Discrete) CDF.vi': (
        "math.statistics.probability.discrete_cdf", "uniform_discrete", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (10, False, 2048, 'i32', 'n'),
            (11, False, 2560, 'f64', 'x'),
        )),
    b'Uniform (Discrete) Inverse CDF.vi': (
        "math.statistics.probability.discrete_inverse_cdf", "uniform_discrete", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'i32', 'quantile'),
            (10, False, 2048, 'i32', 'n'),
            (11, False, 2048, 'f64', 'probability'),
        )),
    b'Uniform (Discrete) Moments.vi': (
        "math.statistics.probability.discrete_moments", "uniform_discrete", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (10, False, 2048, 'i32', 'n'),
        )),
    b'Uniform (Discrete) PF.vi': (
        "math.statistics.probability.discrete_pf", "uniform_discrete", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pf'),
            (10, False, 2048, 'i32', 'n'),
            (11, False, 2048, 'i32', 'x'),
        )),
    b'Uniform CDF.vi': (
        "math.statistics.probability.continuous_cdf", "uniform", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'cdf'),
            (9, False, 2048, 'f64', 'xmax'),
            (10, False, 2048, 'f64', 'xmin'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Uniform Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "uniform", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'quantile'),
            (9, False, 2048, 'f64', 'xmax'),
            (10, False, 2560, 'f64', 'xmin'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Uniform Moments.vi': (
        "math.statistics.probability.continuous_moments", "uniform", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 3338, 'f64', 'mean'),
            (9, False, 2048, 'f64', 'xmax'),
            (10, False, 2560, 'f64', 'xmin'),
        )),
    b'Uniform PDF.vi': (
        "math.statistics.probability.continuous_pdf", "uniform", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (9, False, 2048, 'f64', 'xmax'),
            (10, False, 2048, 'f64', 'xmin'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Weibull CDF.vi': (
        "math.statistics.probability.continuous_cdf", "weibull", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'f64', 'cdf'),
            (9, False, 2560, 'f64', 'b'),
            (10, False, 2560, 'f64', 'a'),
            (11, False, 2048, 'f64', 'x'),
        )),
    b'Weibull Inverse CDF.vi': (
        "math.statistics.probability.continuous_inverse_cdf", "weibull", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'f64', 'quantile'),
            (9, False, 2560, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2560, 'f64', 'probability'),
        )),
    b'Weibull Moments.vi': (
        "math.statistics.probability.continuous_moments", "weibull", (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'variance'),
            (3, True, 2304, 'f64', 'mean'),
            (9, False, 2560, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
        )),
    b'Weibull PDF.vi': (
        "math.statistics.probability.continuous_pdf", "weibull", (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'pdf'),
            (9, False, 2048, 'f64', 'b'),
            (10, False, 2048, 'f64', 'a'),
            (11, False, 2048, 'f64', 'x'),
        )),
}

def _distribution_bindings():
    bindings = {}
    for member, (catalog, _, schema) in _DISTRIBUTIONS.items():
        bindings[(member, None)] = (catalog, 120, 12, schema)
    for wrapper, member in (
            (b'Continuous Random.vi', b'Beta Random.vi'),
            (b'Discrete Random.vi', b'Bernoulli Random.vi'),
            (b'Continuous CDF.vi', b'Beta CDF.vi'),
            (b'Continuous Inverse CDF.vi', b'Beta Inverse CDF.vi'),
            (b'Continuous Moments.vi', b'Beta Moments.vi'),
            (b'Continuous PDF.vi', b'Beta PDF.vi'),
            (b'Discrete CDF.vi', b'Bernoulli CDF.vi'),
            (b'Discrete Inverse CDF.vi', b'Bernoulli Inverse CDF.vi'),
            (b'Discrete Moments.vi', b'Bernoulli Moments.vi'),
            (b'Discrete PF.vi', b'Bernoulli PF.vi'),
    ):
        bindings[(wrapper, member)] = bindings[(member, None)]
    return bindings


_MATH_BINDINGS[(b'NI_Gmath.lvlib', b'gmath', b'statdist.llb')].update(_distribution_bindings())

# Reviewed NI linear algebra connectors from vi.lib/Analysis.
# Bind a direct member and its reviewed polymorphic link to the same typed schema.
_MATH_BINDINGS[(b'NI_AALBLAS.lvlib', b'Analysis', b'BLAS.llb')].update({
    (b'dasum - Absolute Values Sum (DBL).vi', None): (
        "math.linear_algebra.blas.asum", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (7, False, 2048, 'i32', 'x_inc'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'daxpy - Scalar-Vector Product (DBL).vi', None): (
        "math.linear_algebra.blas.axpy", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<f64>', 'result'),
            (5, False, 2048, 'i32', 'y_inc'),
            (6, False, 2048, 'f64', 'alpha'),
            (7, False, 2048, 'i32', 'x_inc'),
            (10, False, 68096, 'array<f64>', 'y'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'dcopy - Vector Copy (DBL).vi', None): (
        "math.linear_algebra.blas.copy", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<f64>', 'result'),
            (5, False, 2048, 'i32', 'y_inc'),
            (7, False, 2048, 'i32', 'x_inc'),
            (10, False, 68096, 'array<f64>', 'y'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'dgemm - General Matrix-Matrix Product (DBL).vi', None): (
        "math.linear_algebra.blas.gemm", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<f64,rank=2>', 'result'),
            (4, False, 2048, 'f64', 'beta'),
            (5, False, 2048, 'i32', 'operation_b'),
            (6, False, 2048, 'f64', 'alpha'),
            (7, False, 2048, 'i32', 'operation_a'),
            (9, False, 68096, 'array<f64,rank=2>', 'c'),
            (10, False, 2048, 'array<f64,rank=2>', 'b'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'dgemv - General Matrix-Vector Product (DBL).vi', None): (
        "math.linear_algebra.blas.gemv", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<f64>', 'result'),
            (4, False, 2048, 'f64', 'beta'),
            (6, False, 2048, 'f64', 'alpha'),
            (7, False, 2048, 'i32', 'operation_a'),
            (9, False, 68096, 'array<f64>', 'y'),
            (10, False, 2048, 'array<f64>', 'x'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'dnrm2 - Vector 2-Norm (DBL).vi', None): (
        "math.linear_algebra.blas.nrm2", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (7, False, 2048, 'i32', 'x_inc'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'drot - Givens Rotation (DBL).vi', None): (
        "math.linear_algebra.blas.rot", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 3338, 'array<f64>', 'y_out'),
            (3, True, 3339, 'array<f64>', 'x_out'),
            (5, False, 2048, 'i32', 'y_inc'),
            (7, False, 2048, 'i32', 'x_inc'),
            (8, False, 2048, 'f64', 's'),
            (9, False, 2048, 'f64', 'c'),
            (10, False, 68096, 'array<f64>', 'y'),
            (11, False, 68096, 'array<f64>', 'x'),
        )),
    (b'drotg - Givens Rotation Parameters (DBL).vi', None): (
        "math.linear_algebra.blas.rotg", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 's'),
            (3, True, 2304, 'f64', 'c'),
            (4, True, 3338, 'f64', 'z'),
            (5, True, 3339, 'f64', 'r'),
            (10, False, 4608, 'f64', 'y'),
            (11, False, 4608, 'f64', 'x'),
        )),
    (b'dswap - Vector Swap (DBL).vi', None): (
        "math.linear_algebra.blas.swap", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 3338, 'array<f64>', 'y_out'),
            (3, True, 3339, 'array<f64>', 'x_out'),
            (5, False, 2048, 'i32', 'y_inc'),
            (7, False, 2048, 'i32', 'x_inc'),
            (10, False, 68096, 'array<f64>', 'y'),
            (11, False, 68096, 'array<f64>', 'x'),
        )),
    (b'dsymm - Symmetric Matrix-Matrix Product (DBL).vi', None): (
        "math.linear_algebra.blas.symm", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<f64,rank=2>', 'result'),
            (4, False, 2048, 'f64', 'beta'),
            (5, False, 2048, 'i32', 'side'),
            (6, False, 2048, 'f64', 'alpha'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (9, False, 68096, 'array<f64,rank=2>', 'c'),
            (10, False, 2048, 'array<f64,rank=2>', 'b'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'dsymv - Symmetric Matrix-Vector Product (DBL).vi', None): (
        "math.linear_algebra.blas.dsymv", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<f64>', 'result'),
            (4, False, 2048, 'f64', 'beta'),
            (6, False, 2048, 'f64', 'alpha'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (9, False, 68096, 'array<f64>', 'y'),
            (10, False, 2048, 'array<f64>', 'x'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'dsyr - Symmetric Matrix Rank-1 Update (DBL).vi', None): (
        "math.linear_algebra.blas.dsyr", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<f64,rank=2>', 'result'),
            (6, False, 2048, 'f64', 'alpha'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (10, False, 68096, 'array<f64,rank=2>', 'a'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'dsyr2 - Symmetric Matrix Rank-2 Update (DBL).vi', None): (
        "math.linear_algebra.blas.dsyr2", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<f64,rank=2>', 'result'),
            (6, False, 2048, 'f64', 'alpha'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (9, False, 68096, 'array<f64,rank=2>', 'a'),
            (10, False, 2048, 'array<f64>', 'y'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'dsyr2k - Symmetric Matrix Rank-2k Update (DBL).vi', None): (
        "math.linear_algebra.blas.syr2k", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<f64,rank=2>', 'result'),
            (4, False, 2048, 'f64', 'beta'),
            (6, False, 2048, 'f64', 'alpha'),
            (7, False, 2048, 'i32', 'operation'),
            (8, False, 2048, 'i32', 'matrix_c_type'),
            (9, False, 68096, 'array<f64,rank=2>', 'c'),
            (10, False, 2048, 'array<f64,rank=2>', 'b'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'dsyrk - Symmetric Matrix Rank-k Update (DBL).vi', None): (
        "math.linear_algebra.blas.syrk", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<f64,rank=2>', 'result'),
            (4, False, 2048, 'f64', 'beta'),
            (6, False, 2048, 'f64', 'alpha'),
            (7, False, 2048, 'i32', 'operation_a'),
            (8, False, 2048, 'i32', 'matrix_c_type'),
            (9, False, 68096, 'array<f64,rank=2>', 'c'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'dtrmm - Triangle Matrix-Matrix Product (DBL).vi', None): (
        "math.linear_algebra.blas.trmm", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<f64,rank=2>', 'result'),
            (4, False, 2048, 'i32', 'diagonal'),
            (5, False, 2048, 'i32', 'side'),
            (6, False, 2048, 'f64', 'alpha'),
            (7, False, 2048, 'i32', 'operation_a'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (10, False, 68096, 'array<f64,rank=2>', 'b'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'dtrmv - Triangle Matrix-Vector Product (DBL).vi', None): (
        "math.linear_algebra.blas.trmv", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<f64>', 'result'),
            (4, False, 2048, 'i32', 'diagonal'),
            (7, False, 2048, 'i32', 'operation_a'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (10, False, 68096, 'array<f64>', 'x'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'dtrsm - Solve Linear Eqs (Triangle, multiple) (DBL).vi', None): (
        "math.linear_algebra.blas.trsm", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<f64,rank=2>', 'result'),
            (4, False, 2048, 'i32', 'diagonal'),
            (5, False, 2048, 'i32', 'side'),
            (6, False, 2048, 'f64', 'alpha'),
            (7, False, 2048, 'i32', 'operation_a'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (10, False, 68096, 'array<f64,rank=2>', 'x'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'dtrsv - Solve Linear Eqs (Triangle, single) (DBL).vi', None): (
        "math.linear_algebra.blas.trsv", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<f64>', 'result'),
            (4, False, 2048, 'i32', 'diagonal'),
            (7, False, 2048, 'i32', 'operation_a'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (10, False, 68096, 'array<f64>', 'x'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'dzasum - Absolute Values Sum (CDB).vi', None): (
        "math.linear_algebra.blas.asum", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (7, False, 2048, 'i32', 'x_inc'),
            (11, False, 2048, 'array<c64>', 'x'),
        )),
    (b'dznrm2 - Vector 2-Norm (CDB).vi', None): (
        "math.linear_algebra.blas.nrm2", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (7, False, 2048, 'i32', 'x_inc'),
            (11, False, 2048, 'array<c64>', 'x'),
        )),
    (b'idamax - Max Element Index (DBL).vi', None): (
        "math.linear_algebra.blas.iamax", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'i32', 'result'),
            (7, False, 2048, 'i32', 'x_inc'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'idamin - Min Element Index (DBL).vi', None): (
        "math.linear_algebra.blas.iamin", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'i32', 'result'),
            (7, False, 2048, 'i32', 'x_inc'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'izamax - Max Element Index (CDB).vi', None): (
        "math.linear_algebra.blas.iamax", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'i32', 'result'),
            (7, False, 2048, 'i32', 'x_inc'),
            (11, False, 2048, 'array<c64>', 'x'),
        )),
    (b'izamin - Min Element Index (CDB).vi', None): (
        "math.linear_algebra.blas.iamin", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'i32', 'result'),
            (7, False, 2048, 'i32', 'x_inc'),
            (11, False, 2048, 'array<c64>', 'x'),
        )),
    (b'zaxpy - Scalar-Vector Product (CDB).vi', None): (
        "math.linear_algebra.blas.axpy", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<c64>', 'result'),
            (5, False, 2048, 'i32', 'y_inc'),
            (6, False, 2560, 'c64', 'alpha'),
            (7, False, 2048, 'i32', 'x_inc'),
            (10, False, 2560, 'array<c64>', 'y'),
            (11, False, 2048, 'array<c64>', 'x'),
        )),
    (b'zcopy - Vector Copy (CDB).vi', None): (
        "math.linear_algebra.blas.copy", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<c64>', 'result'),
            (5, False, 2048, 'i32', 'y_inc'),
            (7, False, 2048, 'i32', 'x_inc'),
            (10, False, 2560, 'array<c64>', 'y'),
            (11, False, 2048, 'array<c64>', 'x'),
        )),
    (b'zdrot - Givens Rotation (CDB).vi', None): (
        "math.linear_algebra.blas.rot", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 3338, 'array<c64>', 'y_out'),
            (3, True, 3339, 'array<c64>', 'x_out'),
            (5, False, 2048, 'i32', 'y_inc'),
            (7, False, 2048, 'i32', 'x_inc'),
            (8, False, 2048, 'f64', 's'),
            (9, False, 2048, 'f64', 'c'),
            (10, False, 2560, 'array<c64>', 'y'),
            (11, False, 2560, 'array<c64>', 'x'),
        )),
    (b'zgemm - General Matrix-Matrix Product (CDB).vi', None): (
        "math.linear_algebra.blas.gemm", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<c64,rank=2>', 'result'),
            (4, False, 2560, 'c64', 'beta'),
            (5, False, 2048, 'i32', 'operation_b'),
            (6, False, 2560, 'c64', 'alpha'),
            (7, False, 2048, 'i32', 'operation_a'),
            (9, False, 2560, 'array<c64,rank=2>', 'c'),
            (10, False, 2048, 'array<c64,rank=2>', 'b'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'zgemv - General Matrix-Vector Product (CDB).vi', None): (
        "math.linear_algebra.blas.gemv", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<c64>', 'result'),
            (4, False, 2560, 'c64', 'beta'),
            (6, False, 2560, 'c64', 'alpha'),
            (7, False, 2048, 'i32', 'operation_a'),
            (9, False, 2560, 'array<c64>', 'y'),
            (10, False, 2048, 'array<c64>', 'x'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'zgerc - General Matrix Rank-1 Update with Conjugation (CDB).vi', None): (
        "math.linear_algebra.blas.zgerc", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<c64,rank=2>', 'result'),
            (6, False, 2560, 'c64', 'alpha'),
            (9, False, 2560, 'array<c64,rank=2>', 'a'),
            (10, False, 2048, 'array<c64>', 'y'),
            (11, False, 2048, 'array<c64>', 'x'),
        )),
    (b'zgeru - General Matrix Rank-1 Update (CDB).vi', None): (
        "math.linear_algebra.blas.zgeru", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<c64,rank=2>', 'result'),
            (6, False, 2560, 'c64', 'alpha'),
            (9, False, 2560, 'array<c64,rank=2>', 'a'),
            (10, False, 2048, 'array<c64>', 'y'),
            (11, False, 2048, 'array<c64>', 'x'),
        )),
    (b'zhemm - Hermitian Matrix-Matrix Product (CDB).vi', None): (
        "math.linear_algebra.blas.zhemm", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<c64,rank=2>', 'result'),
            (4, False, 2560, 'c64', 'beta'),
            (5, False, 2048, 'i32', 'side'),
            (6, False, 2560, 'c64', 'alpha'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (9, False, 2560, 'array<c64,rank=2>', 'c'),
            (10, False, 2048, 'array<c64,rank=2>', 'b'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'zhemv - Hermitian Matrix-Vector Product (CDB).vi', None): (
        "math.linear_algebra.blas.zhemv", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<c64>', 'result'),
            (4, False, 2560, 'c64', 'beta'),
            (6, False, 2560, 'c64', 'alpha'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (9, False, 2560, 'array<c64>', 'y'),
            (10, False, 2048, 'array<c64>', 'x'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'zher - Hermitian Matrix Rank-1 Update (CDB).vi', None): (
        "math.linear_algebra.blas.zher", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<c64,rank=2>', 'result'),
            (6, False, 2048, 'f64', 'alpha'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (10, False, 2560, 'array<c64,rank=2>', 'a'),
            (11, False, 2048, 'array<c64>', 'x'),
        )),
    (b'zher2 - Hermitian Matrix Rank-2 Update (CDB).vi', None): (
        "math.linear_algebra.blas.zher2", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<c64,rank=2>', 'result'),
            (6, False, 2560, 'c64', 'alpha'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (9, False, 2560, 'array<c64,rank=2>', 'a'),
            (10, False, 2048, 'array<c64>', 'y'),
            (11, False, 2048, 'array<c64>', 'x'),
        )),
    (b'zher2k - Hermitian Matrix Rank-2k Update (CDB).vi', None): (
        "math.linear_algebra.blas.zher2k", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<c64,rank=2>', 'result'),
            (4, False, 2048, 'f64', 'beta'),
            (6, False, 2560, 'c64', 'alpha'),
            (7, False, 2048, 'i32', 'operation'),
            (8, False, 2048, 'i32', 'matrix_c_type'),
            (9, False, 2560, 'array<c64,rank=2>', 'c'),
            (10, False, 2048, 'array<c64,rank=2>', 'b'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'zherk - Hermitian Matrix Rank-k Update (CDB).vi', None): (
        "math.linear_algebra.blas.zherk", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<c64,rank=2>', 'result'),
            (4, False, 2048, 'f64', 'beta'),
            (6, False, 2048, 'f64', 'alpha'),
            (7, False, 2048, 'i32', 'operation_a'),
            (8, False, 2048, 'i32', 'matrix_c_type'),
            (9, False, 2560, 'array<c64,rank=2>', 'c'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'zrotg - Givens Rotation Parameters (CDB).vi', None): (
        "math.linear_algebra.blas.rotg", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'c64', 's'),
            (3, True, 2304, 'f64', 'c'),
            (4, True, 3338, 'c64', 'z'),
            (5, True, 3339, 'c64', 'r'),
            (10, False, 4608, 'c64', 'y'),
            (11, False, 4608, 'c64', 'x'),
        )),
    (b'zswap - Vector Swap (CDB).vi', None): (
        "math.linear_algebra.blas.swap", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 3338, 'array<c64>', 'y_out'),
            (3, True, 3339, 'array<c64>', 'x_out'),
            (5, False, 2048, 'i32', 'y_inc'),
            (7, False, 2048, 'i32', 'x_inc'),
            (10, False, 2560, 'array<c64>', 'y'),
            (11, False, 2560, 'array<c64>', 'x'),
        )),
    (b'zsymm - Symmetric Matrix-Matrix Product (CDB).vi', None): (
        "math.linear_algebra.blas.symm", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<c64,rank=2>', 'result'),
            (4, False, 2560, 'c64', 'beta'),
            (5, False, 2048, 'i32', 'side'),
            (6, False, 2560, 'c64', 'alpha'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (9, False, 2560, 'array<c64,rank=2>', 'c'),
            (10, False, 2048, 'array<c64,rank=2>', 'b'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'zsyr2k - Symmetric Matrix Rank-2k Update (CDB).vi', None): (
        "math.linear_algebra.blas.syr2k", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<c64,rank=2>', 'result'),
            (4, False, 2560, 'c64', 'beta'),
            (6, False, 2560, 'c64', 'alpha'),
            (7, False, 2048, 'i32', 'operation'),
            (8, False, 2048, 'i32', 'matrix_c_type'),
            (9, False, 2560, 'array<c64,rank=2>', 'c'),
            (10, False, 2048, 'array<c64,rank=2>', 'b'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'zsyrk - Symmetric Matrix Rank-k Update (CDB).vi', None): (
        "math.linear_algebra.blas.syrk", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3337, 'array<c64,rank=2>', 'result'),
            (4, False, 2560, 'c64', 'beta'),
            (6, False, 2560, 'c64', 'alpha'),
            (7, False, 2048, 'i32', 'operation_a'),
            (8, False, 2048, 'i32', 'matrix_c_type'),
            (9, False, 2560, 'array<c64,rank=2>', 'c'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'ztrmm - Triangle Matrix-Matrix Product (CDB).vi', None): (
        "math.linear_algebra.blas.trmm", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<c64,rank=2>', 'result'),
            (4, False, 2048, 'i32', 'diagonal'),
            (5, False, 2048, 'i32', 'side'),
            (6, False, 2560, 'c64', 'alpha'),
            (7, False, 2048, 'i32', 'operation_a'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (10, False, 2560, 'array<c64,rank=2>', 'b'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'ztrmv - Triangle Matrix-Vector Product (CDB).vi', None): (
        "math.linear_algebra.blas.trmv", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<c64>', 'result'),
            (4, False, 2048, 'i32', 'diagonal'),
            (7, False, 2048, 'i32', 'operation_a'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (10, False, 2560, 'array<c64>', 'x'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'ztrsm - Solve Linear Eqs (Triangle, multiple) (CDB).vi', None): (
        "math.linear_algebra.blas.trsm", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<c64,rank=2>', 'result'),
            (4, False, 2048, 'i32', 'diagonal'),
            (5, False, 2048, 'i32', 'side'),
            (6, False, 2560, 'c64', 'alpha'),
            (7, False, 2048, 'i32', 'operation_a'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (10, False, 2560, 'array<c64,rank=2>', 'x'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'ztrsv - Solve Linear Eqs (Triangle, single) (CDB).vi', None): (
        "math.linear_algebra.blas.trsv", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'array<c64>', 'result'),
            (4, False, 2048, 'i32', 'diagonal'),
            (7, False, 2048, 'i32', 'operation_a'),
            (8, False, 2048, 'i32', 'matrix_a_type'),
            (10, False, 2560, 'array<c64>', 'x'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
})

_MATH_BINDINGS[(b'NI_AALBLAS.lvlib', b'Analysis', b'BLAS.llb')].update({
    (b'gemm - General Matrix-Matrix Product.vi', b'dgemm - General Matrix-Matrix Product (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALBLAS.lvlib', b'Analysis', b'BLAS.llb')][(b'dgemm - General Matrix-Matrix Product (DBL).vi', None)],
    (b'gemv - General Matrix-Vector Product.vi', b'dgemv - General Matrix-Vector Product (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALBLAS.lvlib', b'Analysis', b'BLAS.llb')][(b'dgemv - General Matrix-Vector Product (DBL).vi', None)],
    (b'symm - Symmetric Matrix-Matrix Product.vi', b'dsymm - Symmetric Matrix-Matrix Product (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALBLAS.lvlib', b'Analysis', b'BLAS.llb')][(b'dsymm - Symmetric Matrix-Matrix Product (DBL).vi', None)],
    (b'syr2k - Symmetric Matrix Rank-2k Update.vi', b'dsyr2k - Symmetric Matrix Rank-2k Update (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALBLAS.lvlib', b'Analysis', b'BLAS.llb')][(b'dsyr2k - Symmetric Matrix Rank-2k Update (DBL).vi', None)],
    (b'syrk - Symmetric Matrix Rank-k Update.vi', b'dsyrk - Symmetric Matrix Rank-k Update (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALBLAS.lvlib', b'Analysis', b'BLAS.llb')][(b'dsyrk - Symmetric Matrix Rank-k Update (DBL).vi', None)],
    (b'trmm - Triangle Matrix-Matrix Product.vi', b'dtrmm - Triangle Matrix-Matrix Product (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALBLAS.lvlib', b'Analysis', b'BLAS.llb')][(b'dtrmm - Triangle Matrix-Matrix Product (DBL).vi', None)],
    (b'trmv - Triangle Matrix-Vector Product.vi', b'dtrmv - Triangle Matrix-Vector Product (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALBLAS.lvlib', b'Analysis', b'BLAS.llb')][(b'dtrmv - Triangle Matrix-Vector Product (DBL).vi', None)],
    (b'trsm - Solve Linear Eqs (Triangle, multiple).vi', b'dtrsm - Solve Linear Eqs (Triangle, multiple) (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALBLAS.lvlib', b'Analysis', b'BLAS.llb')][(b'dtrsm - Solve Linear Eqs (Triangle, multiple) (DBL).vi', None)],
    (b'trsv - Solve Linear Eqs (Triangle, single).vi', b'dtrsv - Solve Linear Eqs (Triangle, single) (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALBLAS.lvlib', b'Analysis', b'BLAS.llb')][(b'dtrsv - Solve Linear Eqs (Triangle, single) (DBL).vi', None)],
})

_MATH_BINDINGS[(b'NI_AALBase.lvlib', b'Analysis', b'7linalg.llb')].update({
    (b'Complex Matrix Exp.vi', None): (
        "math.linear_algebra.matrix_exp", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3331, 'array<c64,rank=2>', 'result'),
            (3, False, 2560, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Matrix Logarithm.vi', None): (
        "math.linear_algebra.matrix_log", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3331, 'array<c64,rank=2>', 'result'),
            (3, False, 2560, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Matrix Power.vi', None): (
        "math.linear_algebra.matrix_power", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3331, 'array<c64,rank=2>', 'result'),
            (2, False, 2048, 'i32', 'n'),
            (3, False, 2560, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Matrix Square Root.vi', None): (
        "math.linear_algebra.matrix_sqrt", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3331, 'array<c64,rank=2>', 'result'),
            (3, False, 2560, 'array<c64,rank=2>', 'a'),
        )),
    (b'Real Matrix Logarithm.vi', None): (
        "math.linear_algebra.matrix_log", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64,rank=2>', 'result'),
            (2, False, 2048, 'u16', 'logarithm_option'),
            (3, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'Real Matrix Square Root.vi', None): (
        "math.linear_algebra.matrix_sqrt", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64,rank=2>', 'result'),
            (3, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
})

_MATH_BINDINGS[(b'NI_AALBase.lvlib', b'Analysis', b'7linalg.llb')].update({
    (b'Matrix Logarithm.vi', b'Real Matrix Logarithm.vi'):
        _MATH_BINDINGS[(b'NI_AALBase.lvlib', b'Analysis', b'7linalg.llb')][(b'Real Matrix Logarithm.vi', None)],
    (b'Matrix Square Root.vi', b'Real Matrix Square Root.vi'):
        _MATH_BINDINGS[(b'NI_AALBase.lvlib', b'Analysis', b'7linalg.llb')][(b'Real Matrix Square Root.vi', None)],
})

_MATH_BINDINGS[(b'NI_AALBase.lvlib', b'Analysis', b'baseanly.llb')].update({
    (b'A x Vector.vi', None): (
        "math.linear_algebra.matrix_multiply", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64>', 'result'),
            (2, False, 2048, 'array<f64>', 'b'),
            (3, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'Complex A x B.vi', None): (
        "math.linear_algebra.matrix_multiply", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64,rank=2>', 'result'),
            (2, False, 2048, 'array<c64,rank=2>', 'b'),
            (3, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex A x Vector.vi', None): (
        "math.linear_algebra.matrix_multiply", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64>', 'result'),
            (2, False, 2048, 'array<c64>', 'b'),
            (3, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Determinant.vi', None): (
        "math.linear_algebra.determinant", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'c64', 'result'),
            (2, False, 2560, 'enum<"labview.enum.de148f499a3d5dcfbbab9241",u32>', 'matrix_type'),
            (3, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Dot Product.vi', None): (
        "math.linear_algebra.dot_product", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'c64', 'result'),
            (2, False, 68096, 'array<c64>', 'y'),
            (3, False, 2048, 'array<c64>', 'x'),
        )),
    (b'Complex Inverse Matrix.vi', None): (
        "math.linear_algebra.inverse_matrix", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3331, 'array<c64,rank=2>', 'result'),
            (2, False, 2048, 'enum<"labview.enum.5f2aeacc648cdca82cb3fcfd",u32>', 'matrix_type'),
            (3, False, 2560, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Outer Product.vi', None): (
        "math.linear_algebra.outer_product", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64,rank=2>', 'result'),
            (2, False, 2048, 'array<c64>', 'y'),
            (3, False, 2048, 'array<c64>', 'x'),
        )),
    (b'Complex Vector x A.vi', None): (
        "math.linear_algebra.matrix_multiply", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64>', 'result'),
            (2, False, 2048, 'array<c64,rank=2>', 'b'),
            (3, False, 2048, 'array<c64>', 'a'),
        )),
    (b'Real A x B.vi', None): (
        "math.linear_algebra.matrix_multiply", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64,rank=2>', 'result'),
            (2, False, 2048, 'array<f64,rank=2>', 'b'),
            (3, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'Real Determinant.vi', None): (
        "math.linear_algebra.determinant", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'f64', 'result'),
            (2, False, 2560, 'enum<"labview.enum.de148f499a3d5dcfbbab9241",u32>', 'matrix_type'),
            (3, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'Real Inverse Matrix.vi', None): (
        "math.linear_algebra.inverse_matrix", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3331, 'array<f64,rank=2>', 'result'),
            (2, False, 2048, 'enum<"labview.enum.5f2aeacc648cdca82cb3fcfd",u32>', 'matrix_type'),
            (3, False, 2560, 'array<f64,rank=2>', 'a'),
        )),
    (b'Vector x A.vi', None): (
        "math.linear_algebra.matrix_multiply", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64>', 'result'),
            (2, False, 2048, 'array<f64,rank=2>', 'b'),
            (3, False, 2048, 'array<f64>', 'a'),
        )),
})

_MATH_BINDINGS[(b'NI_AALBase.lvlib', b'Analysis', b'baseanly.llb')].update({
    (b'A x B.vi', b'Real A x B.vi'):
        _MATH_BINDINGS[(b'NI_AALBase.lvlib', b'Analysis', b'baseanly.llb')][(b'Real A x B.vi', None)],
    (b'Determinant.vi', b'Real Determinant.vi'):
        _MATH_BINDINGS[(b'NI_AALBase.lvlib', b'Analysis', b'baseanly.llb')][(b'Real Determinant.vi', None)],
    (b'Inverse Matrix.vi', b'Real Inverse Matrix.vi'):
        _MATH_BINDINGS[(b'NI_AALBase.lvlib', b'Analysis', b'baseanly.llb')][(b'Real Inverse Matrix.vi', None)],
})

_MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')].update({
    (b'Complex Back Transform Eigenvectors.vi', None): (
        "math.linear_algebra.back_transform_eigenvectors", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'array<c64,rank=2>', 'result'),
            (6, False, 4096, 'array<f64>', 'scale'),
            (7, False, 2048, 'u16', 'job'),
            (8, False, 2048, 'u16', 'side'),
            (9, False, 4096, 'i32', 'index_high'),
            (10, False, 4096, 'i32', 'index_low'),
            (11, False, 2560, 'array<c64,rank=2>', 'eigenvectors'),
        )),
    (b'Complex Characteristic Polynomial.vi', None): (
        "math.linear_algebra.characteristic_polynomial", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64>', 'result'),
            (3, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Cholesky Factorization.vi', None): (
        "math.linear_algebra.cholesky", 18, 3, (
            (0, False, 2560, 'array<c64,rank=2>', 'a'),
            (1, True, 3328, 'array<c64,rank=2>', 'result'),
            (2, True, 2304, 'i32', 'error'),
        )),
    (b'Complex Conjugate Transpose Matrix.vi', None): (
        "array.matrix.transpose", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64,rank=2>', 'result'),
            (11, False, 2048, 'array<c64,rank=2>', 'matrix'),
        )),
    (b'Complex Eigenvalues and Vectors.vi', None): (
        "math.linear_algebra.eigenvalues_vectors", 80, 6, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3333, 'array<c64,rank=2>', 'eigenvectors'),
            (2, True, 2304, 'array<c64>', 'eigenvalues'),
            (3, False, 2560, 'i32', 'output_option'),
            (4, False, 2560, 'i32', 'matrix_type'),
            (5, False, 2560, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Generalized Eigenvalues and Vectors.vi', None): (
        "math.linear_algebra.generalized_eigenvalues_vectors", 104, 9, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64,rank=2>', 'eigenvectors'),
            (3, True, 2304, 'array<c64>', 'eigenvalues'),
            (6, False, 2048, 'i32', 'output_option'),
            (7, False, 2048, 'array<c64,rank=2>', 'b'),
            (8, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Generalized SVD Decomposition.vi', None): (
        "math.linear_algebra.generalized_svd", 264, 16, (
            (0, False, 2048, 'array<c64,rank=2>', 'a'),
            (3, True, 2304, 'array<f64>', 'singular_values'),
            (4, True, 2304, 'array<c64,rank=2>', 'u'),
            (5, False, 2048, 'array<c64,rank=2>', 'b'),
            (6, True, 2304, 'array<c64,rank=2>', 'v'),
            (7, False, 2048, 'bool', 'values_only'),
            (8, True, 2304, 'array<f64,rank=2>', 'c'),
            (9, False, 2048, 'u16', 'svd_option'),
            (10, True, 2304, 'array<f64,rank=2>', 's'),
            (14, True, 2304, 'array<c64,rank=2>', 'r'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Complex Hessenberg Decomposition.vi', None): (
        "math.linear_algebra.hessenberg", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64,rank=2>', 'q'),
            (3, True, 3339, 'array<c64,rank=2>', 'result'),
            (9, False, 2560, 'i32', 'index_high'),
            (10, False, 2560, 'i32', 'index_low'),
            (11, False, 2560, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Kronecker Product.vi', None): (
        "math.linear_algebra.kronecker_product", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64,rank=2>', 'result'),
            (10, False, 2048, 'array<c64,rank=2>', 'b'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex LU Factorization.vi', None): (
        "math.linear_algebra.lu", 66, 5, (
            (0, False, 2560, 'array<c64,rank=2>', 'a'),
            (1, True, 2304, 'array<c64,rank=2>', 'l'),
            (2, True, 2304, 'array<c64,rank=2>', 'u'),
            (3, True, 2304, 'array<i32,rank=2>', 'p'),
            (4, True, 2304, 'i32', 'error'),
        )),
    (b'Complex Lyapunov Equations.vi', None): (
        "math.linear_algebra.lyapunov_equations", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'scale'),
            (3, True, 3338, 'array<c64,rank=2>', 'result'),
            (8, False, 2048, 'i32', 'equation_type'),
            (9, False, 2560, 'i32', 'matrix_type'),
            (10, False, 2560, 'array<c64,rank=2>', 'b'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Matrix Balance.vi', None): (
        "math.linear_algebra.matrix_balance", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'i32', 'index_high'),
            (2, True, 2304, 'i32', 'index_low'),
            (3, True, 3339, 'array<c64,rank=2>', 'result'),
            (4, True, 2304, 'array<f64>', 'scale'),
            (10, False, 2048, 'u16', 'job'),
            (11, False, 2560, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex QR Decomposition.vi', None): (
        "math.linear_algebra.qr", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<i32,rank=2>', 'p'),
            (2, True, 2304, 'array<c64,rank=2>', 'r'),
            (3, True, 2304, 'array<c64,rank=2>', 'q'),
            (9, False, 2048, 'u16', 'q_option'),
            (10, False, 2048, 'bool', 'pivot'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex QZ Decomposition.vi', None): (
        "math.linear_algebra.qz", 264, 16, (
            (0, False, 2560, 'array<c64,rank=2>', 'a'),
            (3, True, 2304, 'array<c64,rank=2>', 'eigenvectors'),
            (4, True, 3328, 'array<c64,rank=2>', 'q'),
            (5, False, 2560, 'array<c64,rank=2>', 'b'),
            (6, True, 3333, 'array<c64,rank=2>', 'z'),
            (7, False, 2048, 'i32', 'decomposition_type'),
            (8, True, 2304, 'array<c64>', 'alpha'),
            (9, False, 2048, 'u16', 'order'),
            (10, True, 2304, 'array<c64>', 'beta'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Complex SVD Decomposition.vi', None): (
        "math.linear_algebra.svd", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64,rank=2>', 'v'),
            (2, True, 2304, 'array<c64,rank=2>', 's'),
            (3, True, 2304, 'array<c64,rank=2>', 'u'),
            (5, True, 2304, 'array<f64>', 'singular_values'),
            (9, False, 2048, 'u16', 'svd_option'),
            (10, False, 2048, 'bool', 'values_only'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Schur Decomposition.vi', None): (
        "math.linear_algebra.schur", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64>', 'eigenvalues'),
            (2, True, 2304, 'array<c64,rank=2>', 'vectors'),
            (3, True, 3339, 'array<c64,rank=2>', 'result'),
            (9, False, 2048, 'u16', 'order'),
            (10, False, 2048, 'bool', 'compute_vectors'),
            (11, False, 2560, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Sylvester Equations.vi', None): (
        "math.linear_algebra.sylvester_equations", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'bool', 'perturbed'),
            (2, True, 2304, 'f64', 'scale'),
            (3, True, 3337, 'array<c64,rank=2>', 'result'),
            (4, False, 2560, 'i32', 'matrix_type'),
            (6, False, 2048, 'u16', 'operation_b'),
            (7, False, 2048, 'u16', 'operation_a'),
            (8, False, 2048, 'u16', 'sign'),
            (9, False, 2560, 'array<c64,rank=2>', 'c'),
            (10, False, 2048, 'array<c64,rank=2>', 'b'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Create Special Complex Matrix.vi', None): (
        "math.linear_algebra.special_matrix", 192, 7, (
            (0, False, 2048, 'i32', 'matrix_type'),
            (1, False, 2560, 'i32', 'matrix_size'),
            (3, False, 68096, 'array<c64>', 'x'),
            (4, False, 2048, 'array<c64>', 'y'),
            (5, True, 2304, 'array<c64,rank=2>', 'result'),
            (6, True, 2304, 'i32', 'error'),
        )),
    (b'Real Back Transform Eigenvectors.vi', None): (
        "math.linear_algebra.back_transform_eigenvectors", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'array<f64,rank=2>', 'result'),
            (6, False, 4096, 'array<f64>', 'scale'),
            (7, False, 2048, 'u16', 'job'),
            (8, False, 2048, 'u16', 'side'),
            (9, False, 4096, 'i32', 'index_high'),
            (10, False, 4096, 'i32', 'index_low'),
            (11, False, 2560, 'array<f64,rank=2>', 'eigenvectors'),
        )),
    (b'Real Eigenvalues and Vectors.vi', None): (
        "math.linear_algebra.eigenvalues_vectors", 80, 6, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64,rank=2>', 'eigenvectors'),
            (2, True, 2304, 'array<c64>', 'eigenvalues'),
            (3, False, 2560, 'i32', 'output_option'),
            (4, False, 2048, 'i32', 'matrix_type'),
            (5, False, 2560, 'array<f64,rank=2>', 'a'),
        )),
    (b'Real Generalized Eigenvalues and Vectors.vi', None): (
        "math.linear_algebra.generalized_eigenvalues_vectors", 104, 9, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64,rank=2>', 'eigenvectors'),
            (3, True, 2304, 'array<c64>', 'eigenvalues'),
            (6, False, 2048, 'i32', 'output_option'),
            (7, False, 2048, 'array<f64,rank=2>', 'b'),
            (8, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'Real Generalized SVD Decomposition.vi', None): (
        "math.linear_algebra.generalized_svd", 264, 16, (
            (0, False, 2048, 'array<f64,rank=2>', 'a'),
            (3, True, 2304, 'array<f64>', 'singular_values'),
            (4, True, 2304, 'array<f64,rank=2>', 'u'),
            (5, False, 2048, 'array<f64,rank=2>', 'b'),
            (6, True, 2304, 'array<f64,rank=2>', 'v'),
            (7, False, 2048, 'bool', 'values_only'),
            (8, True, 2304, 'array<f64,rank=2>', 'c'),
            (9, False, 2048, 'u16', 'svd_option'),
            (10, True, 2304, 'array<f64,rank=2>', 's'),
            (14, True, 2304, 'array<f64,rank=2>', 'r'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Real Hessenberg Decomposition.vi', None): (
        "math.linear_algebra.hessenberg", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<f64,rank=2>', 'q'),
            (3, True, 3339, 'array<f64,rank=2>', 'result'),
            (9, False, 2560, 'i32', 'index_high'),
            (10, False, 2560, 'i32', 'index_low'),
            (11, False, 2560, 'array<f64,rank=2>', 'a'),
        )),
    (b'Real Kronecker Product.vi', None): (
        "math.linear_algebra.kronecker_product", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64,rank=2>', 'result'),
            (10, False, 2048, 'array<f64,rank=2>', 'b'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'Real LU Factorization.vi', None): (
        "math.linear_algebra.lu", 66, 5, (
            (0, False, 2560, 'array<f64,rank=2>', 'a'),
            (1, True, 2304, 'array<f64,rank=2>', 'l'),
            (2, True, 2304, 'array<f64,rank=2>', 'u'),
            (3, True, 2304, 'array<i32,rank=2>', 'p'),
            (4, True, 2304, 'i32', 'error'),
        )),
    (b'Real Lyapunov Equations.vi', None): (
        "math.linear_algebra.lyapunov_equations", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'scale'),
            (3, True, 3338, 'array<f64,rank=2>', 'result'),
            (8, False, 2048, 'i32', 'equation_type'),
            (9, False, 2560, 'i32', 'matrix_type'),
            (10, False, 2560, 'array<f64,rank=2>', 'b'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'Real Matrix Balance.vi', None): (
        "math.linear_algebra.matrix_balance", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'i32', 'index_high'),
            (2, True, 2304, 'i32', 'index_low'),
            (3, True, 3339, 'array<f64,rank=2>', 'result'),
            (4, True, 2304, 'array<f64>', 'scale'),
            (10, False, 2048, 'u16', 'job'),
            (11, False, 2560, 'array<f64,rank=2>', 'a'),
        )),
    (b'Real QR Decomposition.vi', None): (
        "math.linear_algebra.qr", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<i32,rank=2>', 'p'),
            (2, True, 2304, 'array<f64,rank=2>', 'r'),
            (3, True, 2304, 'array<f64,rank=2>', 'q'),
            (9, False, 2048, 'u16', 'q_option'),
            (10, False, 2048, 'bool', 'pivot'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'Real QZ Decomposition.vi', None): (
        "math.linear_algebra.qz", 264, 16, (
            (0, False, 2560, 'array<f64,rank=2>', 'a'),
            (3, True, 2304, 'array<c64,rank=2>', 'eigenvectors'),
            (4, True, 3328, 'array<f64,rank=2>', 'q'),
            (5, False, 2560, 'array<f64,rank=2>', 'b'),
            (6, True, 3333, 'array<f64,rank=2>', 'z'),
            (7, False, 2048, 'i32', 'decomposition_type'),
            (8, True, 2304, 'array<c64>', 'alpha'),
            (9, False, 2048, 'u16', 'order'),
            (10, True, 2304, 'array<f64>', 'beta'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Real SVD Decomposition.vi', None): (
        "math.linear_algebra.svd", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64,rank=2>', 'v'),
            (2, True, 2304, 'array<f64,rank=2>', 's'),
            (3, True, 2304, 'array<f64,rank=2>', 'u'),
            (5, True, 2304, 'array<f64>', 'singular_values'),
            (9, False, 2048, 'u16', 'svd_option'),
            (10, False, 2048, 'bool', 'values_only'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'Real Schur Decomposition.vi', None): (
        "math.linear_algebra.schur", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64>', 'eigenvalues'),
            (2, True, 2304, 'array<f64,rank=2>', 'vectors'),
            (3, True, 3339, 'array<f64,rank=2>', 'result'),
            (9, False, 2048, 'u16', 'order'),
            (10, False, 2048, 'bool', 'compute_vectors'),
            (11, False, 2560, 'array<f64,rank=2>', 'a'),
        )),
    (b'Real Sylvester Equations.vi', None): (
        "math.linear_algebra.sylvester_equations", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'bool', 'perturbed'),
            (2, True, 2304, 'f64', 'scale'),
            (3, True, 3337, 'array<f64,rank=2>', 'result'),
            (4, False, 2560, 'i32', 'matrix_type'),
            (6, False, 2048, 'u16', 'operation_b'),
            (7, False, 2048, 'u16', 'operation_a'),
            (8, False, 2048, 'u16', 'sign'),
            (9, False, 2560, 'array<f64,rank=2>', 'c'),
            (10, False, 2048, 'array<f64,rank=2>', 'b'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'Real Transpose Matrix.vi', None): (
        "array.matrix.transpose", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64,rank=2>', 'result'),
            (11, False, 2048, 'array<f64,rank=2>', 'matrix'),
        )),
    (b'Solve Complex Linear Equations (multiple right hand).vi', None): (
        "math.linear_algebra.solve_linear_equations", 56, 5, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64,rank=2>', 'result'),
            (2, False, 2048, 'enum<"labview.enum.5f2aeacc648cdca82cb3fcfd",u32>', 'matrix_type'),
            (3, False, 2048, 'array<c64,rank=2>', 'b'),
            (4, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Solve Complex Linear Equations (single right hand).vi', None): (
        "math.linear_algebra.solve_linear_equations", 56, 5, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3331, 'array<c64>', 'result'),
            (2, False, 2048, 'enum<"labview.enum.5f2aeacc648cdca82cb3fcfd",u32>', 'matrix_type'),
            (3, False, 68096, 'array<c64>', 'b'),
            (4, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Solve Linear Equations (multiple right hand).vi', None): (
        "math.linear_algebra.solve_linear_equations", 56, 5, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64,rank=2>', 'result'),
            (2, False, 2048, 'enum<"labview.enum.5f2aeacc648cdca82cb3fcfd",u32>', 'matrix_type'),
            (3, False, 2048, 'array<f64,rank=2>', 'b'),
            (4, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'Solve Linear Equations (single right hand).vi', None): (
        "math.linear_algebra.solve_linear_equations", 56, 5, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3331, 'array<f64>', 'result'),
            (2, False, 2048, 'enum<"labview.enum.5f2aeacc648cdca82cb3fcfd",u32>', 'matrix_type'),
            (3, False, 68096, 'array<f64>', 'b'),
            (4, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
})

_MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')].update({
    (b'Back Transform Eigenvectors.vi', b'Real Back Transform Eigenvectors.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real Back Transform Eigenvectors.vi', None)],
    (b'Eigenvalues and Vectors.vi', b'Real Eigenvalues and Vectors.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real Eigenvalues and Vectors.vi', None)],
    (b'Generalized Eigenvalues and Vectors.vi', b'Real Generalized Eigenvalues and Vectors.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real Generalized Eigenvalues and Vectors.vi', None)],
    (b'Generalized SVD Decomposition.vi', b'Real Generalized SVD Decomposition.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real Generalized SVD Decomposition.vi', None)],
    (b'Hessenberg Decomposition.vi', b'Real Hessenberg Decomposition.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real Hessenberg Decomposition.vi', None)],
    (b'Kronecker Product.vi', b'Real Kronecker Product.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real Kronecker Product.vi', None)],
    (b'LU Factorization.vi', b'Real LU Factorization.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real LU Factorization.vi', None)],
    (b'Lyapunov Equations.vi', b'Real Lyapunov Equations.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real Lyapunov Equations.vi', None)],
    (b'Matrix Balance.vi', b'Real Matrix Balance.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real Matrix Balance.vi', None)],
    (b'QR Decomposition.vi', b'Real QR Decomposition.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real QR Decomposition.vi', None)],
    (b'QZ Decomposition.vi', b'Real QZ Decomposition.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real QZ Decomposition.vi', None)],
    (b'SVD Decomposition.vi', b'Real SVD Decomposition.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real SVD Decomposition.vi', None)],
    (b'Schur Decomposition.vi', b'Real Schur Decomposition.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real Schur Decomposition.vi', None)],
    (b'Solve Linear Equations.vi', b'Solve Linear Equations (single right hand).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Solve Linear Equations (single right hand).vi', None)],
    (b'Sylvester Equations.vi', b'Real Sylvester Equations.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real Sylvester Equations.vi', None)],
    (b'Transpose Matrix.vi', b'Real Transpose Matrix.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'7linalg.llb')][(b'Real Transpose Matrix.vi', None)],
})

_MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'_algsub.llb')].update({
    (b'Complex Matrix Condition Number.vi', None): (
        "math.linear_algebra.condition_number", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'f64', 'result'),
            (2, False, 2560, 'i32', 'norm_type'),
            (3, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Matrix Norm.vi', None): (
        "math.linear_algebra.matrix_norm", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'f64', 'result'),
            (2, False, 2560, 'i32', 'norm_type'),
            (3, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Matrix Rank.vi', None): (
        "math.linear_algebra.matrix_rank", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'i32', 'result'),
            (2, False, 2560, 'f64', 'tolerance'),
            (3, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Matrix Trace.vi', None): (
        "math.linear_algebra.trace", 18, 3, (
            (0, False, 2048, 'array<c64,rank=2>', 'a'),
            (1, True, 2304, 'c64', 'result'),
            (2, True, 2304, 'i32', 'error'),
        )),
    (b'Complex Pseudoinverse Matrix.vi', None): (
        "math.linear_algebra.pseudoinverse", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3331, 'array<c64,rank=2>', 'result'),
            (2, False, 2560, 'f64', 'tolerance'),
            (3, False, 2560, 'array<c64,rank=2>', 'a'),
        )),
    (b'Complex Vector Norm.vi', None): (
        "math.linear_algebra.vector_norm", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (9, False, 2560, 'f64', 'p'),
            (10, False, 2048, 'u16', 'norm_type'),
            (11, False, 2048, 'array<c64>', 'x'),
        )),
    (b'Real Vector Norm.vi', None): (
        "math.linear_algebra.vector_norm", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (9, False, 2560, 'f64', 'p'),
            (10, False, 2048, 'u16', 'norm_type'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'Test Complex Matrix Type.vi', None): (
        "math.linear_algebra.test_matrix_type", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'bool', 'result'),
            (9, False, 2048, 'f64', 'tolerance'),
            (10, False, 2048, 'i32', 'matrix_type'),
            (11, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
})

_MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'_algsub.llb')].update({
    (b'Vector Norm.vi', b'Real Vector Norm.vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'_algsub.llb')][(b'Real Vector Norm.vi', None)],
})

_MATH_BINDINGS[(b'NI_AAL_LinAlg.lvlib', b'Analysis', b'7linalg.llb')].update({
    (b'Cholesky Factorization Rank-1 Update (CDB).vi', None): (
        "math.linear_algebra.cholesky_update", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'array<c64,rank=2>', 'result'),
            (9, False, 2048, 'i32', 'method'),
            (10, False, 68096, 'array<c64>', 'x'),
            (11, False, 68096, 'array<c64,rank=2>', 'r'),
        )),
    (b'Subspaces Angle (1D).vi', None): (
        "math.linear_algebra.subspaces_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (10, False, 68096, 'array<f64>', 'b'),
            (11, False, 68096, 'array<f64>', 'a'),
        )),
    (b'Subspaces Angle (2D 1D).vi', None): (
        "math.linear_algebra.subspaces_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (10, False, 68096, 'array<f64>', 'b'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
    (b'Subspaces Angle (2D).vi', None): (
        "math.linear_algebra.subspaces_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (10, False, 2048, 'array<f64,rank=2>', 'b'),
            (11, False, 2048, 'array<f64,rank=2>', 'a'),
        )),
})

_MATH_BINDINGS[(b'NI_AAL_LinAlg.lvlib', b'Analysis', b'7linalg.llb')].update({
    (b'Subspaces Angle.vi', b'Subspaces Angle (1D).vi'):
        _MATH_BINDINGS[(b'NI_AAL_LinAlg.lvlib', b'Analysis', b'7linalg.llb')][(b'Subspaces Angle (1D).vi', None)],
})

# Verified NI polynomial members with their exact connector types.
# Bind a direct member and its reviewed polymorphic link to the same typed schema.
_MATH_BINDINGS.setdefault((b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb'), {}).update({
    (b'1D Linear Evaluation (CDB).vi', None): (
        "math.polynomial.linear_evaluate", 56, 5, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3332, 'array<c64>', 'result'),
            (2, False, 2048, 'c64', 'b'),
            (3, False, 2048, 'c64', 'a'),
            (4, False, 68096, 'array<c64>', 'x'),
        )),
    (b'1D Polynomial Evaluation (CDB).vi', None): (
        "math.polynomial.evaluate", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64>', 'result'),
            (2, False, 133120, 'array<c64>', 'p'),
            (3, False, 133120, 'array<c64>', 'x'),
        )),
    (b'1D Polynomial Evaluation (DBL).vi', None): (
        "math.polynomial.evaluate", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64>', 'result'),
            (2, False, 133120, 'array<f64>', 'p'),
            (3, False, 133120, 'array<f64>', 'x'),
        )),
    (b'1D Rational Polynomial Evaluation (CDB).vi', None): (
        "math.polynomial.rational_evaluate", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64>', 'result'),
            (9, False, 133120, 'array<c64>', 'x'),
            (10, False, 133120, 'array<c64>', 'denominator'),
            (11, False, 133120, 'array<c64>', 'numerator'),
        )),
    (b'1D Rational Polynomial Evaluation (DBL).vi', None): (
        "math.polynomial.rational_evaluate", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'result'),
            (9, False, 133120, 'array<f64>', 'x'),
            (10, False, 133120, 'array<f64>', 'denominator'),
            (11, False, 133120, 'array<f64>', 'numerator'),
        )),
    (b'2D Linear Evaluation (CDB).vi', None): (
        "math.polynomial.linear_evaluate", 56, 5, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3332, 'array<c64,rank=2>', 'result'),
            (2, False, 2048, 'c64', 'b'),
            (3, False, 2048, 'c64', 'a'),
            (4, False, 68096, 'array<c64,rank=2>', 'x'),
        )),
    (b'2D Linear Evaluation (DBL).vi', None): (
        "math.polynomial.linear_evaluate", 56, 5, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3332, 'array<f64,rank=2>', 'result'),
            (2, False, 2048, 'f64', 'b'),
            (3, False, 2048, 'f64', 'a'),
            (4, False, 68096, 'array<f64,rank=2>', 'x'),
        )),
    (b'2D Polynomial Evaluation (CDB).vi', None): (
        "math.polynomial.evaluate", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64,rank=2>', 'result'),
            (2, False, 133120, 'array<c64>', 'p'),
            (3, False, 2048, 'array<c64,rank=2>', 'x'),
        )),
    (b'2D Polynomial Evaluation (DBL).vi', None): (
        "math.polynomial.evaluate", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64,rank=2>', 'result'),
            (2, False, 133120, 'array<f64>', 'p'),
            (3, False, 2048, 'array<f64,rank=2>', 'x'),
        )),
    (b'Add Polynomials (CDB).vi', None): (
        "math.polynomial.add", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64>', 'result'),
            (8, False, 2048, 'u16', 'threshold_type'),
            (9, False, 2560, 'f64', 'threshold'),
            (10, False, 68096, 'array<c64>', 'q'),
            (11, False, 68096, 'array<c64>', 'p'),
        )),
    (b'Add Polynomials (DBL).vi', None): (
        "math.polynomial.add", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'result'),
            (8, False, 2048, 'u16', 'threshold_type'),
            (9, False, 2560, 'f64', 'threshold'),
            (10, False, 68096, 'array<f64>', 'q'),
            (11, False, 68096, 'array<f64>', 'p'),
        )),
    (b'Add Rational Polynomials (CDB).vi', None): (
        "math.polynomial.rational_add", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64>', 'denominator_out'),
            (3, True, 2304, 'array<c64>', 'numerator_out'),
            (4, False, 2048, 'u16', 'threshold_type'),
            (6, False, 2560, 'f64', 'threshold'),
            (8, False, 2048, 'array<c64>', 'denominator2'),
            (9, False, 2048, 'array<c64>', 'numerator2'),
            (10, False, 2048, 'array<c64>', 'denominator'),
            (11, False, 2048, 'array<c64>', 'numerator'),
        )),
    (b'Add Rational Polynomials (DBL).vi', None): (
        "math.polynomial.rational_add", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<f64>', 'denominator_out'),
            (3, True, 2304, 'array<f64>', 'numerator_out'),
            (4, False, 2048, 'u16', 'threshold_type'),
            (6, False, 2560, 'f64', 'threshold'),
            (8, False, 2048, 'array<f64>', 'denominator2'),
            (9, False, 2048, 'array<f64>', 'numerator2'),
            (10, False, 2048, 'array<f64>', 'denominator'),
            (11, False, 2048, 'array<f64>', 'numerator'),
        )),
    (b'Create Orthogonal Polynomial.vi', None): (
        "math.polynomial.orthogonal", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'result'),
            (9, False, 2560, 'f64', 'alpha'),
            (10, False, 2048, 'i32', 'order'),
            (11, False, 2048, 'enum<"labview.enum.801af1cabda9311f5d90bbfd",u16>', 'type'),
        )),
    (b'Create Polynomial From PFE.vi', None): (
        "math.polynomial.from_pfe", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64>', 'denominator'),
            (3, True, 2304, 'array<c64>', 'numerator'),
            (7, False, 68096, 'array<i32>', 'multiplicity'),
            (8, False, 2048, 'u16', 'option'),
            (9, False, 68096, 'array<c64,rank=2>', 'residues'),
            (10, False, 68096, 'array<c64>', 'poles'),
            (11, False, 133120, 'array<c64>', 'polynomial'),
        )),
    (b'Create Polynomial From Roots (CDB).vi', None): (
        "math.polynomial.from_roots", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64>', 'result'),
            (11, False, 133120, 'array<c64>', 'roots'),
        )),
    (b'Divide Polynomials (CDB).vi', None): (
        "math.polynomial.divide", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64>', 'remainder'),
            (3, True, 2304, 'array<c64>', 'quotient'),
            (8, False, 2048, 'u16', 'threshold_type'),
            (9, False, 2560, 'f64', 'threshold'),
            (10, False, 133120, 'array<c64>', 'q'),
            (11, False, 133120, 'array<c64>', 'p'),
        )),
    (b'Divide Polynomials (DBL).vi', None): (
        "math.polynomial.divide", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<f64>', 'remainder'),
            (3, True, 2304, 'array<f64>', 'quotient'),
            (8, False, 2048, 'u16', 'threshold_type'),
            (9, False, 2560, 'f64', 'threshold'),
            (10, False, 133120, 'array<f64>', 'q'),
            (11, False, 133120, 'array<f64>', 'p'),
        )),
    (b'Divide Rational Polynomials (CDB).vi', None): (
        "math.polynomial.rational_divide", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64>', 'denominator_out'),
            (3, True, 2304, 'array<c64>', 'numerator_out'),
            (4, False, 2048, 'u16', 'threshold_type'),
            (6, False, 2560, 'f64', 'threshold'),
            (8, False, 2048, 'array<c64>', 'denominator2'),
            (9, False, 2048, 'array<c64>', 'numerator2'),
            (10, False, 2048, 'array<c64>', 'denominator'),
            (11, False, 2048, 'array<c64>', 'numerator'),
        )),
    (b'Divide Rational Polynomials (DBL).vi', None): (
        "math.polynomial.rational_divide", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<f64>', 'denominator_out'),
            (3, True, 2304, 'array<f64>', 'numerator_out'),
            (4, False, 2048, 'u16', 'threshold_type'),
            (6, False, 2560, 'f64', 'threshold'),
            (8, False, 2048, 'array<f64>', 'denominator2'),
            (9, False, 2048, 'array<f64>', 'numerator2'),
            (10, False, 2048, 'array<f64>', 'denominator'),
            (11, False, 2048, 'array<f64>', 'numerator'),
        )),
    (b'Evaluate Polynomial with Matrix (CDB).vi', None): (
        "math.polynomial.matrix_evaluate", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64,rank=2>', 'result'),
            (2, False, 133120, 'array<c64>', 'p'),
            (3, False, 2048, 'array<c64,rank=2>', 'a'),
        )),
    (b'GCD of P(x) and Q(x) (CDB).vi', None): (
        "math.polynomial.gcd", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64>', 'result'),
            (8, False, 2048, 'u16', 'algorithm'),
            (9, False, 2048, 'f64', 'tolerance'),
            (10, False, 133120, 'array<c64>', 'q'),
            (11, False, 133120, 'array<c64>', 'p'),
        )),
    (b'Indefinite Integral of Polynomial (CDB).vi', None): (
        "math.polynomial.primitive", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64>', 'result'),
            (11, False, 133120, 'array<c64>', 'p'),
        )),
    (b'LCM of P(x) and Q(x) (CDB).vi', None): (
        "math.polynomial.lcm", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64>', 'result'),
            (8, False, 2048, 'u16', 'algorithm'),
            (9, False, 2048, 'f64', 'tolerance'),
            (10, False, 133120, 'array<c64>', 'q'),
            (11, False, 133120, 'array<c64>', 'p'),
        )),
    (b'Multiply Polynomials (CDB).vi', None): (
        "math.polynomial.multiply", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64>', 'result'),
            (8, False, 2048, 'u16', 'threshold_type'),
            (9, False, 2560, 'f64', 'threshold'),
            (10, False, 2048, 'array<c64>', 'q'),
            (11, False, 2048, 'array<c64>', 'p'),
        )),
    (b'Multiply Polynomials (DBL).vi', None): (
        "math.polynomial.multiply", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'result'),
            (8, False, 2048, 'u16', 'threshold_type'),
            (9, False, 2560, 'f64', 'threshold'),
            (10, False, 2048, 'array<f64>', 'q'),
            (11, False, 2048, 'array<f64>', 'p'),
        )),
    (b'Multiply Rational Polynomials (CDB).vi', None): (
        "math.polynomial.rational_multiply", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64>', 'denominator_out'),
            (3, True, 2304, 'array<c64>', 'numerator_out'),
            (4, False, 2048, 'u16', 'threshold_type'),
            (6, False, 2560, 'f64', 'threshold'),
            (8, False, 2048, 'array<c64>', 'denominator2'),
            (9, False, 2048, 'array<c64>', 'numerator2'),
            (10, False, 2048, 'array<c64>', 'denominator'),
            (11, False, 2048, 'array<c64>', 'numerator'),
        )),
    (b'Multiply Rational Polynomials (DBL).vi', None): (
        "math.polynomial.rational_multiply", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<f64>', 'denominator_out'),
            (3, True, 2304, 'array<f64>', 'numerator_out'),
            (4, False, 2048, 'u16', 'threshold_type'),
            (6, False, 2560, 'f64', 'threshold'),
            (8, False, 2048, 'array<f64>', 'denominator2'),
            (9, False, 2048, 'array<f64>', 'numerator2'),
            (10, False, 2048, 'array<f64>', 'denominator'),
            (11, False, 2048, 'array<f64>', 'numerator'),
        )),
    (b'Negative Feedback with Rational Polynomials (CDB).vi', None): (
        "math.polynomial.negative_feedback", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64>', 'denominator_out'),
            (3, True, 2304, 'array<c64>', 'numerator_out'),
            (8, False, 2048, 'array<c64>', 'denominator2'),
            (9, False, 2048, 'array<c64>', 'numerator2'),
            (10, False, 2048, 'array<c64>', 'denominator'),
            (11, False, 2048, 'array<c64>', 'numerator'),
        )),
    (b'Normalize with Highest Den Term (CDB).vi', None): (
        "math.polynomial.normalize_high", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64>', 'denominator_out'),
            (3, True, 2304, 'array<c64>', 'numerator_out'),
            (10, False, 133120, 'array<c64>', 'denominator'),
            (11, False, 133120, 'array<c64>', 'numerator'),
        )),
    (b'Normalize with Lowest Den Term (CDB).vi', None): (
        "math.polynomial.normalize_low", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64>', 'denominator_out'),
            (3, True, 2304, 'array<c64>', 'numerator_out'),
            (10, False, 133120, 'array<c64>', 'denominator'),
            (11, False, 133120, 'array<c64>', 'numerator'),
        )),
    (b'Order of Polynomial (CDB).vi', None): (
        "math.polynomial.order", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'i32', 'order'),
            (11, False, 133120, 'array<c64>', 'p'),
        )),
    (b'Partial Fraction Expansion.vi', None): (
        "math.polynomial.pfe", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64,rank=2>', 'residues'),
            (2, True, 2304, 'array<c64>', 'poles'),
            (3, True, 2304, 'array<c64>', 'polynomial'),
            (5, True, 2304, 'array<i32>', 'multiplicity'),
            (8, False, 2048, 'u16', 'option'),
            (9, False, 2560, 'f64', 'tolerance'),
            (10, False, 133120, 'array<c64>', 'denominator'),
            (11, False, 133120, 'array<c64>', 'numerator'),
        )),
    (b'Polynomial Eigenvalues and Vectors (CDB).vi', None): (
        "math.polynomial.eigenvalues", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64,rank=2>', 'eigenvectors'),
            (3, True, 2304, 'array<c64>', 'eigenvalues'),
            (10, False, 2560, 'i32', 'output_option'),
            (11, False, 133120, 'array<c64,rank=3>', 'coefficients'),
        )),
    (b'Polynomial Eigenvalues and Vectors (DBL).vi', None): (
        "math.polynomial.eigenvalues", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64,rank=2>', 'eigenvectors'),
            (3, True, 2304, 'array<c64>', 'eigenvalues'),
            (10, False, 2560, 'i32', 'output_option'),
            (11, False, 133120, 'array<f64,rank=3>', 'coefficients'),
        )),
    (b'Polynomial Evaluation.vi', b'Scalar Polynomial Evaluation (DBL).vi'): (
        "math.polynomial.evaluate", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'f64', 'result'),
            (2, False, 133120, 'array<f64>', 'p'),
            (3, False, 2048, 'f64', 'x'),
        )),
    (b'Polynomial Plot (Range).vi', None): (
        "math.polynomial.plot", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'cluster<"X":array<f64>,"Y":array<f64>>', 'plot'),
            (8, False, 133120, 'array<f64>', 'p'),
            (9, False, 2048, 'f64', 'end'),
            (10, False, 2048, 'f64', 'start'),
            (11, False, 2048, 'i32', 'samples'),
        )),
    (b'Polynomial Plot (Samples).vi', None): (
        "math.polynomial.plot", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'cluster<"X":array<f64>,"Y":array<f64>>', 'plot'),
            (8, False, 133120, 'array<f64>', 'p'),
            (11, False, 133632, 'array<f64>', 'x'),
        )),
    (b'Polynomial Roots (CDB).vi', None): (
        "math.polynomial.roots", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64>', 'roots'),
            (10, False, 2048, 'u16', 'refine'),
            (11, False, 133120, 'array<c64>', 'p'),
        )),
    (b'Polynomial Roots (DBL).vi', None): (
        "math.polynomial.roots", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64>', 'roots'),
            (10, False, 2048, 'u16', 'refine'),
            (11, False, 133120, 'array<f64>', 'p'),
        )),
    (b'Polynomials Composition (CDB).vi', None): (
        "math.polynomial.compose", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64>', 'result'),
            (8, False, 2048, 'u16', 'threshold_type'),
            (9, False, 2560, 'f64', 'threshold'),
            (10, False, 2048, 'array<c64>', 'q'),
            (11, False, 68096, 'array<c64>', 'p'),
        )),
    (b'Polynomials Composition (DBL).vi', None): (
        "math.polynomial.compose", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'result'),
            (8, False, 2048, 'u16', 'threshold_type'),
            (9, False, 2560, 'f64', 'threshold'),
            (10, False, 2048, 'array<f64>', 'q'),
            (11, False, 68096, 'array<f64>', 'p'),
        )),
    (b'Positive Feedback with Rational Polynomials (CDB).vi', None): (
        "math.polynomial.positive_feedback", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64>', 'denominator_out'),
            (3, True, 2304, 'array<c64>', 'numerator_out'),
            (8, False, 2048, 'array<c64>', 'denominator2'),
            (9, False, 2048, 'array<c64>', 'numerator2'),
            (10, False, 2048, 'array<c64>', 'denominator'),
            (11, False, 2048, 'array<c64>', 'numerator'),
        )),
    (b'Remove Residue from Denominator (CDB).vi', None): (
        "math.polynomial.remove_residue", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 3338, 'array<c64>', 'denominator_out'),
            (3, True, 2304, 'array<c64>', 'numerator_out'),
            (10, False, 68096, 'array<c64>', 'denominator'),
            (11, False, 133120, 'array<c64>', 'numerator'),
        )),
    (b'Remove Zero Coefficients (CDB).vi', None): (
        "math.polynomial.remove_zeros", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'i32', 'removed'),
            (3, True, 2304, 'array<c64>', 'result'),
            (9, False, 2048, 'u16', 'threshold_type'),
            (10, False, 2560, 'f64', 'threshold'),
            (11, False, 133120, 'array<c64>', 'p'),
        )),
    (b'Roots Classification.vi', None): (
        "math.polynomial.classify_roots", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<c64>', 'unpaired_roots'),
            (2, True, 2304, 'array<c64>', 'paired_roots'),
            (3, True, 2304, 'array<f64>', 'real_roots'),
            (9, False, 2048, 'f64', 'pair_tolerance'),
            (10, False, 2048, 'f64', 'real_tolerance'),
            (11, False, 133120, 'array<c64>', 'roots'),
        )),
    (b'Scalar Polynomial Evaluation (CDB).vi', None): (
        "math.polynomial.evaluate", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'c64', 'result'),
            (2, False, 133120, 'array<c64>', 'p'),
            (3, False, 2048, 'c64', 'x'),
        )),
    (b'Sort Complex Numbers.vi', None): (
        "math.polynomial.sort_complex", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<i32>', 'indices'),
            (3, True, 2304, 'array<c64>', 'result'),
            (9, False, 2048, 'u16', 'method'),
            (10, False, 2048, 'enum<"labview.enum.9622f2bc2dfb0c8d538d20ee",u16>', 'order'),
            (11, False, 133120, 'array<c64>', 'numbers'),
        )),
    (b'Subtract Polynomials (CDB).vi', None): (
        "math.polynomial.subtract", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64>', 'result'),
            (8, False, 2048, 'u16', 'threshold_type'),
            (9, False, 2560, 'f64', 'threshold'),
            (10, False, 68096, 'array<c64>', 'q'),
            (11, False, 68096, 'array<c64>', 'p'),
        )),
    (b'Subtract Polynomials (DBL).vi', None): (
        "math.polynomial.subtract", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'result'),
            (8, False, 2048, 'u16', 'threshold_type'),
            (9, False, 2560, 'f64', 'threshold'),
            (10, False, 68096, 'array<f64>', 'q'),
            (11, False, 68096, 'array<f64>', 'p'),
        )),
    (b'Subtract Rational Polynomials (CDB).vi', None): (
        "math.polynomial.rational_subtract", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64>', 'denominator_out'),
            (3, True, 2304, 'array<c64>', 'numerator_out'),
            (4, False, 2048, 'u16', 'threshold_type'),
            (6, False, 2560, 'f64', 'threshold'),
            (8, False, 2048, 'array<c64>', 'denominator2'),
            (9, False, 2048, 'array<c64>', 'numerator2'),
            (10, False, 2048, 'array<c64>', 'denominator'),
            (11, False, 2048, 'array<c64>', 'numerator'),
        )),
    (b'Subtract Rational Polynomials (DBL).vi', None): (
        "math.polynomial.rational_subtract", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<f64>', 'denominator_out'),
            (3, True, 2304, 'array<f64>', 'numerator_out'),
            (4, False, 2048, 'u16', 'threshold_type'),
            (6, False, 2560, 'f64', 'threshold'),
            (8, False, 2048, 'array<f64>', 'denominator2'),
            (9, False, 2048, 'array<f64>', 'numerator2'),
            (10, False, 2048, 'array<f64>', 'denominator'),
            (11, False, 2048, 'array<f64>', 'numerator'),
        )),
    (b'Unique Numbers and Multiplicity (CDB).vi', None): (
        "math.polynomial.unique", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<u32>', 'multiplicity'),
            (3, True, 2304, 'array<c64>', 'result'),
            (11, False, 133120, 'array<c64>', 'numbers'),
        )),
    (b'Unique Numbers and Multiplicity (DBL).vi', None): (
        "math.polynomial.unique", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<u32>', 'multiplicity'),
            (3, True, 2304, 'array<f64>', 'result'),
            (11, False, 133120, 'array<f64>', 'numbers'),
        )),
    (b'nth Derivative of Polynomial (CDB).vi', None): (
        "math.polynomial.derivative", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<c64>', 'result'),
            (10, False, 2048, 'i32', 'order'),
            (11, False, 133120, 'array<c64>', 'p'),
        )),
    (b'nth Derivative of Rational Polynomial (CDB).vi', None): (
        "math.polynomial.rational_derivative", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<c64>', 'denominator_out'),
            (3, True, 2304, 'array<c64>', 'numerator_out'),
            (9, False, 2560, 'i32', 'order'),
            (10, False, 133120, 'array<c64>', 'denominator'),
            (11, False, 133120, 'array<c64>', 'numerator'),
        )),
})

_MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')].update({
    (b'1D Rational Polynomial Evaluation.vi', b'1D Rational Polynomial Evaluation (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'1D Rational Polynomial Evaluation (DBL).vi', None)],
    (b'Add Polynomials.vi', b'Add Polynomials (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'Add Polynomials (DBL).vi', None)],
    (b'Add Rational Polynomials.vi', b'Add Rational Polynomials (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'Add Rational Polynomials (DBL).vi', None)],
    (b'Divide Polynomials.vi', b'Divide Polynomials (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'Divide Polynomials (DBL).vi', None)],
    (b'Divide Rational Polynomials.vi', b'Divide Rational Polynomials (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'Divide Rational Polynomials (DBL).vi', None)],
    (b'Multiply Polynomials.vi', b'Multiply Polynomials (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'Multiply Polynomials (DBL).vi', None)],
    (b'Multiply Rational Polynomials.vi', b'Multiply Rational Polynomials (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'Multiply Rational Polynomials (DBL).vi', None)],
    (b'Polynomial Eigenvalues and Vectors.vi', b'Polynomial Eigenvalues and Vectors (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'Polynomial Eigenvalues and Vectors (DBL).vi', None)],
    (b'Polynomial Plot.vi', b'Polynomial Plot (Samples).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'Polynomial Plot (Samples).vi', None)],
    (b'Polynomial Roots.vi', b'Polynomial Roots (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'Polynomial Roots (DBL).vi', None)],
    (b'Polynomials Composition.vi', b'Polynomials Composition (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'Polynomials Composition (DBL).vi', None)],
    (b'Subtract Polynomials.vi', b'Subtract Polynomials (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'Subtract Polynomials (DBL).vi', None)],
    (b'Subtract Rational Polynomials.vi', b'Subtract Rational Polynomials (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'Subtract Rational Polynomials (DBL).vi', None)],
    (b'Unique Numbers and Multiplicity.vi', b'Unique Numbers and Multiplicity (DBL).vi'):
        _MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'polynomials.llb')][(b'Unique Numbers and Multiplicity (DBL).vi', None)],
})

_MATH_BINDINGS.setdefault((b'NI_AAL_Polynomial.lvlib', b'Analysis', b'polynomials.llb'), {}).update({
    (b'Legendre Polynomial.vi', None): (
        "math.polynomial.legendre", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (8, False, 2048, 'i32', 'type'),
            (9, False, 2048, 'i32', 'm'),
            (10, False, 2560, 'i32', 'n'),
            (11, False, 2048, 'f64', 'x'),
        )),
})

_MATH_BINDINGS.setdefault((b'NI_Gmath.lvlib', b'gmath', b'function.llb'), {}).update({
    (b'Bessel Polynomial.vi', None): (
        "math.polynomial.bessel", 16, 3, (
            (0, True, 3330, 'f64', 'result'),
            (1, False, 2560, 'u32', 'n'),
            (2, False, 2560, 'f64', 'x'),
        )),
    (b'Chebyshev Polynomial.vi', None): (
        "math.polynomial.chebyshev", 16, 3, (
            (0, True, 2304, 'f64', 'result'),
            (1, False, 2048, 'u32', 'n'),
            (2, False, 2048, 'f64', 'x'),
        )),
})

_MATH_BINDINGS.setdefault((b'NI_Gmath.lvlib', b'gmath', b'opti.llb'), {}).update({
    (b'Pade Approximation.vi', None): (
        "math.polynomial.pade", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<f64>', 'denominator'),
            (3, True, 2304, 'array<f64>', 'numerator'),
            (9, False, 2048, 'i32', 'n'),
            (10, False, 2560, 'i32', 'm'),
            (11, False, 68096, 'array<f64>', 'derivatives'),
        )),
})

# NI interpolation instances. Port ranks and specialized library owner identify the overload.
_MATH_BINDINGS[(b'NI_Gmath.lvlib', b'gmath', b'interp.llb')].update({
    (b'Create Interpolating Polynomial.vi', None): (
        "math.interpolation.create_interpolating_polynomial", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'cluster<"x locations":array<f64>,"coefficients":array<f64,rank=2>>', 'piecewise_polynomial'),
            (10, False, 133120, 'array<f64,rank=2>', 'coefficients'),
            (11, False, 133120, 'array<f64>', 'x_locations'),
        )),
    (b'Create Mesh Grid (2D) (x array).vi', None): (
        "math.interpolation.create_mesh_grid_2d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<f64,rank=2>', 'y'),
            (3, True, 2304, 'array<f64,rank=2>', 'x'),
            (11, False, 133120, 'array<f64>', 'domain'),
        )),
    (b'Evaluate Interpolating Polynomial.vi', None): (
        "math.interpolation.evaluate_interpolating_polynomial", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'yi'),
            (9, False, 133120, 'array<f64>', 'xi'),
            (11, False, 2048, 'cluster<"x locations":array<f64>,"coefficients":array<f64,rank=2>>', 'piecewise_polynomial'),
        )),
    (b'Hermite Interpolation 1D.vi', None): (
        "math.interpolation.hermite_interpolation_1d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'cluster<"x locations":array<f64>,"coefficients":array<f64,rank=2>>', 'piecewise_polynomial'),
            (3, True, 2304, 'array<f64>', 'yi'),
            (9, False, 133120, 'array<f64>', 'xi'),
            (10, False, 133120, 'array<f64>', 'x'),
            (11, False, 133120, 'array<f64>', 'y'),
        )),
    (b'Interpolate 1D Fourier.vi', None): (
        "math.interpolation.interpolate_1d_fourier", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3337, 'f64', 'dt_out'),
            (2, True, 3338, 'i32', 'interpolation_size'),
            (3, True, 3339, 'array<f64>', 'y'),
            (6, False, 2048, 'u16', 'type'),
            (9, False, 2560, 'f64', 'dt_in'),
            (10, False, 2560, 'i32', 'n'),
            (11, False, 68096, 'array<f64>', 'x'),
        )),
    (b'Interpolate 2D (1d xi,yi).vi', None): (
        "math.interpolation.interpolate_2d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64,rank=2>', 'yi_used'),
            (2, True, 2304, 'array<f64,rank=2>', 'xi_used'),
            (3, True, 3339, 'array<f64,rank=2>', 'zi'),
            (4, False, 2560, 'i32', 'ntimes'),
            (6, False, 2048, 'array<f64>', 'yi'),
            (7, False, 2048, 'i32', 'method'),
            (8, False, 2048, 'array<f64>', 'xi'),
            (9, False, 2048, 'array<f64>', 'y'),
            (10, False, 2048, 'array<f64>', 'x'),
            (11, False, 68096, 'array<f64,rank=2>', 'z'),
        )),
    (b'Interpolate 2D (2d X,Y).vi', None): (
        "math.interpolation.interpolate_2d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64,rank=2>', 'yi_used'),
            (2, True, 2304, 'array<f64,rank=2>', 'xi_used'),
            (3, True, 3339, 'array<f64,rank=2>', 'zi'),
            (4, False, 2560, 'i32', 'ntimes'),
            (6, False, 133120, 'array<f64,rank=2>', 'yi'),
            (7, False, 2048, 'i32', 'method'),
            (8, False, 133120, 'array<f64,rank=2>', 'xi'),
            (9, False, 133120, 'array<f64,rank=2>', 'y'),
            (10, False, 133120, 'array<f64,rank=2>', 'x'),
            (11, False, 68096, 'array<f64,rank=2>', 'z'),
        )),
    (b'Spline Interpolation 1D.vi', None): (
        "math.interpolation.spline_interpolation_1d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'cluster<"x locations":array<f64>,"coefficients":array<f64,rank=2>>', 'piecewise_polynomial'),
            (3, True, 2304, 'array<f64>', 'yi'),
            (4, False, 2048, 'cluster<"boundary":enum<"labview.enum.ffbfa16cd019b1e8ce09b807",u16>,"derivative value":f64>', 'final_boundary'),
            (6, False, 2048, 'cluster<"boundary":enum<"labview.enum.ffbfa16cd019b1e8ce09b807",u16>,"derivative value":f64>', 'initial_boundary'),
            (9, False, 133120, 'array<f64>', 'xi'),
            (10, False, 133120, 'array<f64>', 'x'),
            (11, False, 133120, 'array<f64>', 'y'),
        )),
})

_MATH_BINDINGS[(b'NI_Gmath.lvlib', b'gmath', b'interp.llb')][(b'Interpolate 2D.vi', b'Interpolate 2D (2d X,Y).vi')] = (
    _MATH_BINDINGS[(b'NI_Gmath.lvlib', b'gmath', b'interp.llb')][(b'Interpolate 2D (2d X,Y).vi', None)])

_MATH_BINDINGS[(b'NI_AAL_Interpolation.lvlib', b'gmath', b'interp.llb')].update({
    (b'Interpolate 2D Scattered (1D).vi', None): (
        "math.interpolation.interpolate_2d_scattered", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'zi'),
            (6, False, 133120, 'array<f64>', 'yi'),
            (7, False, 2048, 'i32', 'method'),
            (8, False, 133120, 'array<f64>', 'xi'),
            (9, False, 133120, 'array<f64>', 'y'),
            (10, False, 133120, 'array<f64>', 'x'),
            (11, False, 133120, 'array<f64>', 'z'),
        )),
})

_MATH_BINDINGS[(b'NI_AAL_Interpolation.lvlib', b'gmath', b'interp.llb')][(b'Interpolate 2D Scattered.vi', b'Interpolate 2D Scattered (1D).vi')] = (
    _MATH_BINDINGS[(b'NI_AAL_Interpolation.lvlib', b'gmath', b'interp.llb')][(b'Interpolate 2D Scattered (1D).vi', None)])

# NI integer operations. Preserve the signed width of each operand and result.
_MATH_BINDINGS.setdefault((b'NI_AAL_MathFunc.lvlib', b'gmath', b'discrete.llb'), {}).update({
    (b'Check Prime.vi', None): (
        "math.discrete.check_prime", 120, 12, (
            (3, True, 2304, 'bool', 'prime'),
            (11, False, 2560, 'i64', 'n'),
        )),
    (b'Prime Factor.vi', None): (
        "math.discrete.prime_factor", 232, 11, (
            (3, True, 2304, 'array<i64>', 'factors'),
            (10, False, 2560, 'i64', 'n'),
        )),
})

_MATH_BINDINGS.setdefault((b'NI_Gmath.lvlib', b'gmath', b'DiscreteMath.llb'), {}).update({
    (b'Lcm.vi', None): (
        "math.discrete.lcm", 16, 3, (
            (0, True, 2304, 'i64', 'lcm'),
            (1, False, 2560, 'i32', 'y'),
            (2, False, 2560, 'i32', 'x'),
        )),
})

# NI derivative, multidimensional numeric integration and formula quadrature.
_MATH_BINDINGS.setdefault((b'NI_AALPro.lvlib', b'Analysis', b'8numeric.llb'), {}).update({
    (b'2D Numeric Integration.vi', None): (
        "math.calculus.numeric_integration", 56, 5, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'f64', 'result'),
            (2, False, 2048, 'i32', 'integration_method'),
            (3, False, 2048, 'cluster<"dx":f64,"dy":f64>', 'interval_size'),
            (4, False, 2048, 'array<f64,rank=2>', 'input_array'),
        )),
    (b'2D Quadrature (Formula).vi', None): (
        "math.calculus.quadrature", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (8, False, 2048, 'f64', 'tolerance'),
            (9, False, 2048, 'cluster<"x lower limit":f64,"y lower limit":f64>', 'lower_limits'),
            (10, False, 2048, 'cluster<"x upper limit":f64,"y upper limit":f64>', 'upper_limits'),
            (11, False, 2560, 'string', 'integrand'),
        )),
    (b'3D Numeric Integration.vi', None): (
        "math.calculus.numeric_integration", 56, 5, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'f64', 'result'),
            (2, False, 2048, 'i32', 'integration_method'),
            (3, False, 2048, 'cluster<"dx":f64,"dy":f64,"dz":f64>', 'interval_size'),
            (4, False, 2048, 'array<f64,rank=3>', 'input_array'),
        )),
    (b'3D Quadrature (Formula).vi', None): (
        "math.calculus.quadrature", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (8, False, 2048, 'f64', 'tolerance'),
            (9, False, 2048, 'cluster<"x lower limit":f64,"y lower limit":f64,"z lower limit":f64>', 'lower_limits'),
            (10, False, 2048, 'cluster<"x upper limit":f64,"y upper limit":f64,"z upper limit":f64>', 'upper_limits'),
            (11, False, 2560, 'string', 'integrand'),
        )),
})

_MATH_BINDINGS.setdefault((b'NI_AALPro.lvlib', b'Analysis', b'2dsp.llb'), {}).update({
    (b'Derivative x(t).vi', None): (
        "math.calculus.derivative_xt", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'array<f64>', 'dx_dt'),
            (6, False, 2048, 'u16', 'method'),
            (8, False, 2560, 'f64', 'dt'),
            (9, False, 2048, 'array<f64>', 'final_condition'),
            (10, False, 2048, 'array<f64>', 'initial_condition'),
            (11, False, 2560, 'array<f64>', 'x'),
        )),
})

# Strict VI references for NI quadrature, including the resolved polymorphic call.
_MATH_BINDINGS.setdefault((b'NI_AALPro.lvlib', b'Analysis', b'8numeric.llb'), {}).update({
    (b'1D Quadrature (VI).vi', None): (
        "math.calculus.quadrature", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (7, False, 2048, 'variant', 'data'),
            (8, False, 2048, 'f64', 'tolerance'),
            (9, False, 2048, 'f64', 'lower_limit'),
            (10, False, 2048, 'f64', 'upper_limit'),
            (11, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_x":array<f64>,"in_data":variant,"out_value":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'integrand'),
        )),
    (b'2D Quadrature (VI).vi', None): (
        "math.calculus.quadrature", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (7, False, 2560, 'variant', 'data'),
            (8, False, 2048, 'f64', 'tolerance'),
            (9, False, 2048, 'cluster<"x lower limit":f64,"y lower limit":f64>', 'lower_limits'),
            (10, False, 2048, 'cluster<"x upper limit":f64,"y upper limit":f64>', 'upper_limits'),
            (11, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_x":array<f64>,"in_y":array<f64>,"in_data":variant,"out_value":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'integrand'),
        )),
    (b'3D Quadrature (VI).vi', None): (
        "math.calculus.quadrature", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (7, False, 2560, 'variant', 'data'),
            (8, False, 2048, 'f64', 'tolerance'),
            (9, False, 2048, 'cluster<"x lower limit":f64,"y lower limit":f64,"z lower limit":f64>', 'lower_limits'),
            (10, False, 2048, 'cluster<"x upper limit":f64,"y upper limit":f64,"z upper limit":f64>', 'upper_limits'),
            (11, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_x":array<f64>,"in_y":array<f64>,"in_z":array<f64>,"in_data":variant,"out_value":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'integrand'),
        )),
    (b'Quadrature.vi', b'1D Quadrature (VI).vi'): (
        "math.calculus.quadrature", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'result'),
            (7, False, 2048, 'variant', 'data'),
            (8, False, 2048, 'f64', 'tolerance'),
            (9, False, 2048, 'f64', 'lower_limit'),
            (10, False, 2048, 'f64', 'upper_limit'),
            (11, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_x":array<f64>,"in_data":variant,"out_value":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'integrand'),
        )),
})

# NI fitting. The actual specialized member fixes the GS overload.
_MATH_BINDINGS[(b"NI_AALPro.lvlib", b"Analysis", b"6fits.llb")].update({
    (b'1D B-Spline Fit.vi', None): (
        "math.fitting.b_spline_fit", 264, 16, (
            (0, False, 133120, 'array<f64>', 'y'),
            (1, False, 2048, 'i32', 'control_points'),
            (4, True, 2304, 'array<f64>', 'best_fit_y'),
            (5, False, 133120, 'array<f64>', 'x'),
            (6, True, 2304, 'array<f64>', 'best_fit_x'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (12, False, 2048, 'i32', 'degree'),
            (13, False, 2048, 'u16', 'parameter_selection'),
            (14, True, 2304, 'f64', 'residue'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'B-Spline Fit.vi', b'1D B-Spline Fit.vi'): (
        "math.fitting.b_spline_fit", 264, 16, (
            (0, False, 133120, 'array<f64>', 'y'),
            (1, False, 2048, 'i32', 'control_points'),
            (4, True, 2304, 'array<f64>', 'best_fit_y'),
            (5, False, 133120, 'array<f64>', 'x'),
            (6, True, 2304, 'array<f64>', 'best_fit_x'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (12, False, 2048, 'i32', 'degree'),
            (13, False, 2048, 'u16', 'parameter_selection'),
            (14, True, 2304, 'f64', 'residue'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Exponential Fit Coefficients.vi', None): (
        "math.fitting.exponential_fit_coefficients", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (4, True, 2304, 'f64', 'amplitude'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'f64', 'damping'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (9, False, 2048, 'f64', 'tolerance'),
            (11, False, 2048, 'u16', 'method'),
            (12, False, 2048, 'bool', 'refine'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'General Polynomial Fit Coefficients.vi', None): (
        "math.fitting.polynomial_fit_coefficients", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (1, False, 2048, 'i32', 'polynomial_order'),
            (2, False, 133120, 'array<cluster<"order":i32,"coefficient":f64>>', 'coefficient_constraints'),
            (4, True, 2304, 'array<f64>', 'coefficients'),
            (5, False, 2048, 'array<f64>', 'x'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (9, False, 2048, 'f64', 'tolerance'),
            (11, False, 2048, 'u16', 'method'),
            (13, False, 2048, 'u16', 'algorithm'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'General Polynomial Fit.vi', None): (
        "math.fitting.polynomial_fit", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (1, False, 2048, 'i32', 'polynomial_order'),
            (2, False, 133120, 'array<cluster<"order":i32,"coefficient":f64>>', 'coefficient_constraints'),
            (4, True, 2304, 'array<f64>', 'best_fit'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'array<f64>', 'coefficients'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (9, False, 2048, 'f64', 'tolerance'),
            (11, False, 2048, 'u16', 'method'),
            (13, False, 2048, 'u16', 'algorithm'),
            (14, True, 2304, 'f64', 'residue'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Linear Fit Coefficients.vi', None): (
        "math.fitting.linear_fit_coefficients", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (4, True, 2304, 'f64', 'slope'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'f64', 'intercept'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (9, False, 2048, 'f64', 'tolerance'),
            (11, False, 2048, 'u16', 'method'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Logarithm Fit Coefficients.vi', None): (
        "math.fitting.logarithm_fit_coefficients", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (1, False, 2048, 'f64', 'base'),
            (4, True, 2304, 'f64', 'amplitude'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'f64', 'scale'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (9, False, 2048, 'f64', 'tolerance'),
            (11, False, 2048, 'u16', 'method'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'nD B-Spline Fit.vi', None): (
        "math.fitting.b_spline_fit", 264, 16, (
            (0, False, 133120, 'array<f64,rank=2>', 'data'),
            (1, False, 2048, 'i32', 'control_points'),
            (4, True, 2304, 'array<f64,rank=2>', 'best_fit'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (12, False, 2048, 'i32', 'degree'),
            (13, False, 2048, 'u16', 'parameter_selection'),
            (14, True, 2304, 'f64', 'residue'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Power Fit Coefficients.vi', None): (
        "math.fitting.power_fit_coefficients", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (4, True, 2304, 'f64', 'amplitude'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'f64', 'power'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (9, False, 2048, 'f64', 'tolerance'),
            (11, False, 2048, 'u16', 'method'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Prediction Interval (Exp).vi', None): (
        "math.fitting.exponential_fit_intervals", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (1, False, 2048, 'f64', 'confidence_level'),
            (4, True, 2304, 'array<f64>', 'upper_bound'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'array<f64>', 'lower_bound'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (9, False, 2048, 'f64', 'amplitude'),
            (11, False, 2048, 'f64', 'damping'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Prediction Interval (Gauss).vi', None): (
        "math.fitting.gaussian_fit_intervals", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (1, False, 2048, 'f64', 'confidence_level'),
            (4, True, 2304, 'array<f64>', 'upper_bound'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'array<f64>', 'lower_bound'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (9, False, 2048, 'f64', 'amplitude'),
            (11, False, 2048, 'f64', 'center'),
            (12, False, 2048, 'f64', 'standard_deviation'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Prediction Interval (Linear).vi', None): (
        "math.fitting.linear_fit_intervals", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (1, False, 2048, 'f64', 'confidence_level'),
            (4, True, 2304, 'array<f64>', 'upper_bound'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'array<f64>', 'lower_bound'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (9, False, 2048, 'f64', 'slope'),
            (11, False, 2048, 'f64', 'intercept'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Prediction Interval (Log).vi', None): (
        "math.fitting.logarithm_fit_intervals", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (1, False, 2048, 'f64', 'confidence_level'),
            (4, True, 2304, 'array<f64>', 'upper_bound'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'array<f64>', 'lower_bound'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (9, False, 2048, 'f64', 'amplitude'),
            (11, False, 2048, 'f64', 'scale'),
            (12, False, 2048, 'f64', 'base'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Prediction Interval (Polynomial).vi', None): (
        "math.fitting.polynomial_fit_intervals", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (1, False, 2048, 'f64', 'confidence_level'),
            (4, True, 2304, 'array<f64>', 'upper_bound'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'array<f64>', 'lower_bound'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (9, False, 2048, 'array<f64>', 'coefficients'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Prediction Interval (Power).vi', None): (
        "math.fitting.power_fit_intervals", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (1, False, 2048, 'f64', 'confidence_level'),
            (4, True, 2304, 'array<f64>', 'upper_bound'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'array<f64>', 'lower_bound'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (9, False, 2048, 'f64', 'amplitude'),
            (11, False, 2048, 'f64', 'power'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Remove Outliers (Index).vi', None): (
        "math.fitting.remove_outliers", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (4, True, 2304, 'array<f64>', 'y_out'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'array<f64>', 'x_out'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (8, True, 2304, 'array<f64>', 'weight_out'),
            (9, False, 2048, 'array<i32>', 'indices'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Remove Outliers (Range).vi', None): (
        "math.fitting.remove_outliers", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (4, True, 2304, 'array<f64>', 'y_out'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'array<f64>', 'x_out'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (8, True, 2304, 'array<f64>', 'weight_out'),
            (9, False, 2048, 'u16', 'range_type'),
            (10, True, 2304, 'array<i32>', 'outlier_indices'),
            (11, False, 2048, 'array<f64>', 'range'),
            (15, True, 2304, 'i32', 'error'),
        )),
    (b'Remove Outliers.vi', b'Remove Outliers (Range).vi'): (
        "math.fitting.remove_outliers", 264, 16, (
            (0, False, 2048, 'array<f64>', 'y'),
            (4, True, 2304, 'array<f64>', 'y_out'),
            (5, False, 2048, 'array<f64>', 'x'),
            (6, True, 2304, 'array<f64>', 'x_out'),
            (7, False, 2048, 'array<f64>', 'weight'),
            (8, True, 2304, 'array<f64>', 'weight_out'),
            (9, False, 2048, 'u16', 'range_type'),
            (10, True, 2304, 'array<i32>', 'outlier_indices'),
            (11, False, 2048, 'array<f64>', 'range'),
            (15, True, 2304, 'i32', 'error'),
        )),
})
_FITTING_VARIANTS = {
    b'Nonlinear Curve Fit LM.vi': "function",
    b'Nonlinear Curve Fit LM bound.vi': "lm",
    b'Nonlinear Curve Fit TRDL bound.vi': "trdl",
    b'Nonlinear Curve Fit Intervals.vi': "function",
    b"Nonlinear Curve Fit LM formula string.vi": "formula",
    b'1D B-Spline Fit.vi': "xy",
    b'Prediction Interval (Exp).vi': "prediction",
    b'Prediction Interval (Gauss).vi': "prediction",
    b'Prediction Interval (Linear).vi': "prediction",
    b'Prediction Interval (Log).vi': "prediction",
    b'Prediction Interval (Polynomial).vi': "prediction",
    b'Prediction Interval (Power).vi': "prediction",
    b'Remove Outliers (Index).vi': "index",
    b'Remove Outliers (Range).vi': "range",
    b'nD B-Spline Fit.vi': "nd",
}

# NI Statistics. Preserve the specialized connector and both sides of each pairing.
_MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'5stat.llb')].update({
    (b'1D ANOVA.vi', None): (
        "math.statistics.anova.anova_1d", 171, 11, (
            (0, True, 2304, 'f64', 'sig_a'),
            (1, False, 2560, 'i32', 'levels_a'),
            (2, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'tss'),
            (4, True, 2304, 'f64', 'msa'),
            (5, False, 2048, 'array<i32>', 'index_a'),
            (6, False, 2048, 'array<f64>', 'x'),
            (7, True, 2304, 'f64', 'f'),
            (8, True, 2304, 'f64', 'mse'),
            (9, True, 2304, 'f64', 'ssa'),
            (10, True, 2304, 'f64', 'sse'),
        )),
    (b'2D ANOVA.vi', None): (
        "math.statistics.anova.anova_2d", 120, 12, (
            (0, True, 2304, 'f64', 'sig_ab'),
            (1, True, 2304, 'f64', 'sig_b'),
            (2, True, 2304, 'f64', 'sig_a'),
            (3, True, 2304, 'array<f64,rank=2>', 'info'),
            (4, True, 2304, 'i32', 'error'),
            (6, False, 2560, 'i32', 'levels_b'),
            (7, False, 2560, 'i32', 'levels_a'),
            (8, False, 2560, 'i32', 'observations_per_cell'),
            (9, False, 2048, 'array<i32>', 'index_b'),
            (10, False, 2048, 'array<i32>', 'index_a'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'Contingency Table.vi', None): (
        "math.statistics.hypothesis.contingency_table", 34, 4, (
            (0, False, 2048, 'array<i32,rank=2>', 'x'),
            (1, True, 2304, 'f64', 'chi_square'),
            (2, True, 2304, 'f64', 'p_value'),
            (3, True, 2304, 'i32', 'error'),
        )),
    (b'RMS (CDB).vi', None): (
        "math.statistics.rms", 18, 3, (
            (0, False, 2048, 'array<c64>', 'x'),
            (1, True, 2304, 'f64', 'rms'),
            (2, True, 2304, 'i32', 'error'),
        )),
})

_MATH_BINDINGS[(b'NI_Gmath.lvlib', b'gmath', b'statdist.llb')].update({
    (b'Correlation Test.vi', None): (
        "math.statistics.hypothesis.correlation_test", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'f64', 'critical'),
            (2, True, 2304, 'f64', 'p_value'),
            (3, True, 2304, 'bool', 'reject'),
            (4, True, 2304, 'f64', 'r'),
            (6, False, 2048, 'i32', 'alternative'),
            (8, False, 2560, 'f64', 'alpha'),
            (9, False, 2048, 'enum<"labview.enum.04374cb3ba3d6556f9422109",u32>', 'type'),
            (10, False, 133120, 'array<f64>', 'y'),
            (11, False, 133120, 'array<f64>', 'x'),
        )),
    (b'Measures of Mean.vi', None): (
        "math.statistics.measures_of_mean", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'mean'),
            (6, False, 2560, 'f64', 'percent'),
            (10, False, 2048, 'enum<"labview.enum.1b8a30d7209faf143e3a7e15",u16>', 'type'),
            (11, False, 2560, 'array<f64>', 'x'),
        )),
    (b'Normal Moments.vi', None): (
        "math.statistics.probability.continuous_moments", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 3337, 'f64', 'variance'),
            (3, True, 3338, 'f64', 'mean'),
            (9, False, 2560, 'f64', 'std'),
            (10, False, 2560, 'f64', 'location'),
            (11, False, 2048, 'f64', 'x'),
        )),
    (b'Sign Test (paired samples).vi', None): (
        "math.statistics.hypothesis.sign_test", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'p_value'),
            (3, True, 2304, 'bool', 'reject'),
            (6, False, 2048, 'i32', 'alternative'),
            (9, False, 2048, 'f64', 'alpha'),
            (10, False, 133120, 'array<f64>', 'y'),
            (11, False, 133120, 'array<f64>', 'x'),
        )),
    (b'Skewness and Kurtosis.vi', None): (
        "math.statistics.skewness_kurtosis", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'kurtosis'),
            (3, True, 2304, 'f64', 'skewness'),
            (10, False, 2048, 'enum<"labview.enum.6f90d18fd7f78683270a1d17",u16>', 'weighting'),
            (11, False, 199168, 'array<f64>', 'x'),
        )),
    (b'st_Percentiles (array).vi', None): (
        "math.statistics.percentiles", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'percentiles'),
            (10, False, 133632, 'array<f64>', 'p'),
            (11, False, 133632, 'array<f64>', 'x'),
        )),
    (b'T Test.vi', None): (
        "math.statistics.hypothesis.t_test", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'cluster<"low":f64,"high":f64>', 'confidence_interval'),
            (2, True, 2304, 'f64', 'p_value'),
            (3, True, 2304, 'bool', 'reject'),
            (4, True, 2304, 'cluster<"sample mean":f64,"sample std":f64,"sample se mean":f64,"sample t value":f64,"t value":f64>', 'test_info'),
            (6, False, 2048, 'i32', 'alternative'),
            (9, False, 2560, 'f64', 'alpha'),
            (10, False, 2048, 'f64', 'mean0'),
            (11, False, 199168, 'array<f64>', 'x'),
        )),
    (b'Wilcoxon Signed-Rank Test (paired samples).vi', None): (
        "math.statistics.hypothesis.wilcoxon", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'p_value'),
            (3, True, 2304, 'bool', 'reject'),
            (6, False, 2048, 'i32', 'alternative'),
            (9, False, 2048, 'f64', 'alpha'),
            (10, False, 133120, 'array<f64>', 'y'),
            (11, False, 199168, 'array<f64>', 'x'),
        )),
    (b'Z Test.vi', None): (
        "math.statistics.hypothesis.z_test", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'cluster<"low":f64,"high":f64>', 'confidence_interval'),
            (2, True, 2304, 'f64', 'p_value'),
            (3, True, 2304, 'bool', 'reject'),
            (4, True, 2304, 'cluster<"sample mean":f64,"sample std":f64,"sample se mean":f64,"sample z value":f64,"z value":f64>', 'test_info'),
            (6, False, 2048, 'i32', 'alternative'),
            (8, False, 2560, 'f64', 'std0'),
            (9, False, 2560, 'f64', 'alpha'),
            (10, False, 2048, 'f64', 'mean0'),
            (11, False, 199168, 'array<f64>', 'x'),
        )),
})

_MATH_BINDINGS[(b'NI_AALBase.lvlib', b'Analysis', b'baseanly.llb')].update({
    (b'Mean (CDB).vi', None): (
        "math.statistics.mean", 18, 3, (
            (0, False, 133120, 'array<c64>', 'x'),
            (1, True, 2304, 'c64', 'mean'),
            (2, True, 2304, 'i32', 'error'),
        )),
    (b'Multimode.vi', None): (
        "math.statistics.mode", 40, 4, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64>', 'modes'),
            (2, False, 2048, 'i32', 'intervals'),
            (3, False, 2048, 'array<f64>', 'x'),
        )),
    (b'Std Deviation and Variance.vi', None): (
        "math.statistics.std_variance", 58, 5, (
            (0, False, 199168, 'array<f64>', 'x'),
            (1, False, 2048, 'enum<"labview.enum.6f90d18fd7f78683270a1d17",u16>', 'weighting'),
            (2, True, 2304, 'f64', 'mean'),
            (3, True, 2304, 'f64', 'std_deviation'),
            (4, True, 2304, 'f64', 'variance'),
        )),
})

_NI_STATISTICS = {
    b'3D ANOVA.vi': "default",
    b'Histogram.vi': "default",
    b'General Histogram.vi': "default",
    b'Chi-Squared (Non-Central) Inverse CDF.vi': "noncentral_chi_squared",
    b'Chi-Squared Inverse CDF.vi': "chi_squared",
    b"Correlation Coefficient (Kendall's Tau).vi": "default",
    b'Correlation Coefficient (Spearman).vi': "default",
    b'Correlation Coefficient.vi': "default",
    b'Covariance Matrix.vi': "default",
    b'MSE.vi': "default",
    b'Mean (DBL).vi': "real",
    b'Measures of Spread.vi': "default",
    b'Median.vi': "default",
    b'Moment about Mean.vi': "default",
    b'RMS (DBL).vi': "real",
    b'Rank Transformation.vi': "default",
    b'Sign Test (median).vi': "median",
    b'Unimode.vi': "unimodal",
    b'Wilcoxon Signed-Rank Test (mean).vi': "median",
    b'st_Percentiles (scalar).vi': "scalar",
    b'1D ANOVA.vi': "default",
    b'2D ANOVA.vi': "default",
    b'Contingency Table.vi': "default",
    b'Correlation Test.vi': "default",
    b'Mean (CDB).vi': "complex",
    b'Measures of Mean.vi': "default",
    b'Multimode.vi': "multimodal",
    b'Normal Moments.vi': "normal",
    b'RMS (CDB).vi': "complex",
    b'Sign Test (paired samples).vi': "paired",
    b'Skewness and Kurtosis.vi': "default",
    b'Std Deviation and Variance.vi': "default",
    b'T Test.vi': "default",
    b'Wilcoxon Signed-Rank Test (paired samples).vi': "paired",
    b'Z Test.vi': "default",
    b'st_Percentiles (array).vi': "array",
}

# NI modified Givens rotations, signed matrix codes on either side.
_MATH_BINDINGS[(b'NI_AALBLAS.lvlib', b'Analysis', b'BLAS.llb')].update({
    (b'drotmg - Fast Givens Rotation Parameters (DBL).vi', None): (
        "math.linear_algebra.blas.drotmg", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 3336, 'f64', 'd2_out'),
            (2, True, 3337, 'f64', 'd1_out'),
            (3, True, 3339, 'f64', 'r'),
            (4, True, 2304, 'array<f64,rank=2>', 'rotation_matrix'),
            (5, True, 2304, 'i32', 'rotation_matrix_flag'),
            (8, False, 4608, 'f64', 'd2_in'),
            (9, False, 4608, 'f64', 'd1_in'),
            (10, False, 4608, 'f64', 'y'),
            (11, False, 4608, 'f64', 'x'),
        )),
    (b'drotm - Fast Givens Rotation (DBL).vi', None): (
        "math.linear_algebra.blas.drotm", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 3338, 'array<f64>', 'y_out'),
            (3, True, 3339, 'array<f64>', 'x_out'),
            (5, False, 2048, 'i32', 'y_inc'),
            (7, False, 2048, 'i32', 'x_inc'),
            (8, False, 2048, 'array<f64,rank=2>', 'rotation_matrix'),
            (9, False, 2048, 'i32', 'rotation_matrix_flag'),
            (10, False, 68096, 'array<f64>', 'y'),
            (11, False, 68096, 'array<f64>', 'x'),
        )),
})

# NI angle operations. Resolve scalar, element-wise and common rotations by connector.
_MATH_BINDINGS[(b'NI_AAL_Angle.lvlib', b'Analysis', b'coordinate.llb')].update({
    (b'Absolute Angle Difference (array).vi', None): (
        "math.geometry.absolute_angle_difference", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'angle_out'),
            (7, False, 2048, 'i32', 'angle_units'),
            (10, False, 70144, 'array<f64>', 'b'),
            (11, False, 70144, 'array<f64>', 'a'),
        )),
    (b'Angle Rotation (array).vi', None): (
        "math.geometry.angle_rotation", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'array<f64>', 'angle_out'),
            (7, False, 2048, 'i32', 'angle_units'),
            (9, False, 2048, 'u16', 'angle_range'),
            (10, False, 135168, 'array<f64>', 'delta'),
            (11, False, 70144, 'array<f64>', 'angle'),
        )),
    (b'Angle Rotation with Same Angle (array).vi', None): (
        "math.geometry.angle_rotation", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'array<f64>', 'angle_out'),
            (7, False, 2048, 'i32', 'angle_units'),
            (9, False, 2048, 'u16', 'angle_range'),
            (10, False, 4096, 'f64', 'delta'),
            (11, False, 70144, 'array<f64>', 'angle'),
        )),
    (b'Bisect Angle (array).vi', None): (
        "math.geometry.bisect_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'angle_out'),
            (7, False, 2048, 'i32', 'angle_units'),
            (9, False, 2048, 'u16', 'angle_range'),
            (10, False, 70144, 'array<f64>', 'end'),
            (11, False, 70144, 'array<f64>', 'start'),
        )),
    (b'Bisect Angle (scalar).vi', None): (
        "math.geometry.bisect_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'f64', 'angle_out'),
            (7, False, 2048, 'i32', 'angle_units'),
            (9, False, 2048, 'u16', 'angle_range'),
            (10, False, 4608, 'f64', 'end'),
            (11, False, 4608, 'f64', 'start'),
        )),
    (b'Bisect Angle.vi', b'Bisect Angle (scalar).vi'): (
        "math.geometry.bisect_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3338, 'f64', 'angle_out'),
            (7, False, 2048, 'i32', 'angle_units'),
            (9, False, 2048, 'u16', 'angle_range'),
            (10, False, 4608, 'f64', 'end'),
            (11, False, 4608, 'f64', 'start'),
        )),
    (b'Check for Included Angle (array).vi', None): (
        "math.geometry.included_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<bool>', 'included'),
            (3, True, 3339, 'array<f64>', 'angle_out'),
            (6, False, 2048, 'bool', 'coerce_angle'),
            (7, False, 2048, 'i32', 'angle_units'),
            (8, False, 2048, 'u16', 'angle_range'),
            (9, False, 135168, 'array<f64>', 'end'),
            (10, False, 135168, 'array<f64>', 'start'),
            (11, False, 70144, 'array<f64>', 'angle'),
        )),
    (b'Complementary Angle (array).vi', None): (
        "math.geometry.complementary_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'angle_out'),
            (7, False, 2048, 'i32', 'angle_units'),
            (11, False, 70144, 'array<f64>', 'angle'),
        )),
    (b'Complementary Angle (scalar).vi', None): (
        "math.geometry.complementary_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'angle_out'),
            (7, False, 2048, 'i32', 'angle_units'),
            (11, False, 4608, 'f64', 'angle'),
        )),
    (b'Complementary Angle.vi', b'Complementary Angle (scalar).vi'): (
        "math.geometry.complementary_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'angle_out'),
            (7, False, 2048, 'i32', 'angle_units'),
            (11, False, 4608, 'f64', 'angle'),
        )),
    (b'Supplementary Angle (array).vi', None): (
        "math.geometry.supplementary_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64>', 'angle_out'),
            (7, False, 2048, 'i32', 'angle_units'),
            (11, False, 70144, 'array<f64>', 'angle'),
        )),
    (b'Supplementary Angle (scalar).vi', None): (
        "math.geometry.supplementary_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'angle_out'),
            (7, False, 2048, 'i32', 'angle_units'),
            (11, False, 4608, 'f64', 'angle'),
        )),
    (b'Supplementary Angle.vi', b'Supplementary Angle (scalar).vi'): (
        "math.geometry.supplementary_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'f64', 'angle_out'),
            (7, False, 2048, 'i32', 'angle_units'),
            (11, False, 4608, 'f64', 'angle'),
        )),
    (b'Wrap Angle (array).vi', None): (
        "math.geometry.wrap_angle", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 3339, 'array<f64>', 'angle_out'),
            (7, False, 2048, 'i32', 'angle_units'),
            (10, False, 2048, 'u16', 'angle_range'),
            (11, False, 70144, 'array<f64>', 'angle'),
        )),
})

_NI_ANGLE_VARIANTS = {
    b'Absolute Angle Difference (array).vi': "labview_array",
    b'Absolute Angle Difference (scalar).vi': "labview_scalar",
    b'Angle Rotation (array).vi': "labview_array",
    b'Angle Rotation (scalar).vi': "labview_scalar",
    b'Angle Rotation with Same Angle (array).vi': "labview_common",
    b'Bisect Angle (array).vi': "labview_array",
    b'Bisect Angle (scalar).vi': "labview_scalar",
    b'Check for Included Angle (array).vi': "labview_array",
    b'Check for Included Angle (scalar).vi': "labview_scalar",
    b'Complementary Angle (array).vi': "labview_array",
    b'Complementary Angle (scalar).vi': "labview_scalar",
    b'Supplementary Angle (array).vi': "labview_array",
    b'Supplementary Angle (scalar).vi': "labview_scalar",
    b'Wrap Angle (array).vi': "labview_array",
    b'Wrap Angle (scalar).vi': "labview_scalar",
}

# NI coordinate operations. Bind the NI specialization, preserving the shift or Euler record.
_MATH_BINDINGS[(b'NI_AALPro.lvlib', b'Analysis', b'coordinate.llb')].update({
    (b'2D Cartesian Coordinate Rotation (Array).vi', None): (
        "math.geometry.rotation_2d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<f64>', 'y_out'),
            (3, True, 2304, 'array<f64>', 'x_out'),
            (9, False, 2048, 'f64', 'theta'),
            (10, False, 2048, 'array<f64>', 'y'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'2D Cartesian Coordinate Rotation.vi', b'2D Cartesian Coordinate Rotation (Array).vi'): (
        "math.geometry.rotation_2d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<f64>', 'y_out'),
            (3, True, 2304, 'array<f64>', 'x_out'),
            (9, False, 2048, 'f64', 'theta'),
            (10, False, 2048, 'array<f64>', 'y'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'2D Cartesian Coordinate Shift (Array).vi', None): (
        "math.geometry.shift_2d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<f64>', 'y_out'),
            (3, True, 2304, 'array<f64>', 'x_out'),
            (8, False, 2048, 'cluster<"dx":f64,"dy":f64>', 'shift'),
            (10, False, 2048, 'array<f64>', 'y'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'2D Cartesian Coordinate Shift (Scalar).vi', None): (
        "math.geometry.shift_2d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'y_out'),
            (3, True, 2304, 'f64', 'x_out'),
            (8, False, 2048, 'cluster<"dx":f64,"dy":f64>', 'shift'),
            (10, False, 2048, 'f64', 'y'),
            (11, False, 2048, 'f64', 'x'),
        )),
    (b'2D Cartesian Coordinate Shift.vi', b'2D Cartesian Coordinate Shift (Array).vi'): (
        "math.geometry.shift_2d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<f64>', 'y_out'),
            (3, True, 2304, 'array<f64>', 'x_out'),
            (8, False, 2048, 'cluster<"dx":f64,"dy":f64>', 'shift'),
            (10, False, 2048, 'array<f64>', 'y'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'3D Cartesian Coordinate Rotation (Direction) (Array).vi', None): (
        "math.geometry.rotation_3d_direction", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64>', 'z_out'),
            (2, True, 2304, 'array<f64>', 'y_out'),
            (3, True, 2304, 'array<f64>', 'x_out'),
            (6, False, 2048, 'u16', 'matrix_type'),
            (8, False, 2048, 'array<f64,rank=2>', 'direction_cosines'),
            (9, False, 2048, 'array<f64>', 'z'),
            (10, False, 2048, 'array<f64>', 'y'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'3D Cartesian Coordinate Rotation (Direction) (Scalar).vi', None): (
        "math.geometry.rotation_3d_direction", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'f64', 'z_out'),
            (2, True, 2304, 'f64', 'y_out'),
            (3, True, 2304, 'f64', 'x_out'),
            (6, False, 2048, 'u16', 'matrix_type'),
            (8, False, 2048, 'array<f64,rank=2>', 'direction_cosines'),
            (9, False, 2048, 'f64', 'z'),
            (10, False, 2048, 'f64', 'y'),
            (11, False, 2048, 'f64', 'x'),
        )),
    (b'3D Cartesian Coordinate Rotation (Direction).vi', b'3D Cartesian Coordinate Rotation (Direction) (Array).vi'): (
        "math.geometry.rotation_3d_direction", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64>', 'z_out'),
            (2, True, 2304, 'array<f64>', 'y_out'),
            (3, True, 2304, 'array<f64>', 'x_out'),
            (6, False, 2048, 'u16', 'matrix_type'),
            (8, False, 2048, 'array<f64,rank=2>', 'direction_cosines'),
            (9, False, 2048, 'array<f64>', 'z'),
            (10, False, 2048, 'array<f64>', 'y'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'3D Cartesian Coordinate Rotation (Euler) (Array).vi', None): (
        "math.geometry.rotation_3d_euler", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64>', 'z_out'),
            (2, True, 2304, 'array<f64>', 'y_out'),
            (3, True, 2304, 'array<f64>', 'x_out'),
            (6, False, 2048, 'u16', 'rotation_order'),
            (8, False, 2048, 'cluster<"phi":f64,"theta":f64,"psi":f64>', 'euler_angles'),
            (9, False, 2048, 'array<f64>', 'z'),
            (10, False, 2048, 'array<f64>', 'y'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'3D Cartesian Coordinate Rotation (Euler) (Scalar).vi', None): (
        "math.geometry.rotation_3d_euler", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'f64', 'z_out'),
            (2, True, 2304, 'f64', 'y_out'),
            (3, True, 2304, 'f64', 'x_out'),
            (6, False, 2048, 'u16', 'rotation_order'),
            (8, False, 2048, 'cluster<"phi":f64,"theta":f64,"psi":f64>', 'euler_angles'),
            (9, False, 2048, 'f64', 'z'),
            (10, False, 2048, 'f64', 'y'),
            (11, False, 2048, 'f64', 'x'),
        )),
    (b'3D Cartesian Coordinate Rotation (Euler).vi', b'3D Cartesian Coordinate Rotation (Euler) (Array).vi'): (
        "math.geometry.rotation_3d_euler", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64>', 'z_out'),
            (2, True, 2304, 'array<f64>', 'y_out'),
            (3, True, 2304, 'array<f64>', 'x_out'),
            (6, False, 2048, 'u16', 'rotation_order'),
            (8, False, 2048, 'cluster<"phi":f64,"theta":f64,"psi":f64>', 'euler_angles'),
            (9, False, 2048, 'array<f64>', 'z'),
            (10, False, 2048, 'array<f64>', 'y'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'3D Cartesian Coordinate Shift (Array).vi', None): (
        "math.geometry.shift_3d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64>', 'z_out'),
            (2, True, 2304, 'array<f64>', 'y_out'),
            (3, True, 2304, 'array<f64>', 'x_out'),
            (8, False, 2048, 'cluster<"dx":f64,"dy":f64,"dz":f64>', 'shift'),
            (9, False, 2048, 'array<f64>', 'z'),
            (10, False, 2048, 'array<f64>', 'y'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'3D Cartesian Coordinate Shift (Scalar).vi', None): (
        "math.geometry.shift_3d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'f64', 'z_out'),
            (2, True, 2304, 'f64', 'y_out'),
            (3, True, 2304, 'f64', 'x_out'),
            (8, False, 2048, 'cluster<"dx":f64,"dy":f64,"dz":f64>', 'shift'),
            (9, False, 2048, 'f64', 'z'),
            (10, False, 2048, 'f64', 'y'),
            (11, False, 2048, 'f64', 'x'),
        )),
    (b'3D Cartesian Coordinate Shift.vi', b'3D Cartesian Coordinate Shift (Array).vi'): (
        "math.geometry.shift_3d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64>', 'z_out'),
            (2, True, 2304, 'array<f64>', 'y_out'),
            (3, True, 2304, 'array<f64>', 'x_out'),
            (8, False, 2048, 'cluster<"dx":f64,"dy":f64,"dz":f64>', 'shift'),
            (9, False, 2048, 'array<f64>', 'z'),
            (10, False, 2048, 'array<f64>', 'y'),
            (11, False, 2048, 'array<f64>', 'x'),
        )),
    (b'3D Coordinate Conversion (Array).vi', None): (
        "math.geometry.coordinate_conversion_3d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64>', 'axis3_out'),
            (2, True, 2304, 'array<f64>', 'axis2_out'),
            (3, True, 2304, 'array<f64>', 'axis1_out'),
            (8, False, 2048, 'u16', 'conversion_type'),
            (9, False, 2048, 'array<f64>', 'axis3'),
            (10, False, 2048, 'array<f64>', 'axis2'),
            (11, False, 2048, 'array<f64>', 'axis1'),
        )),
    (b'3D Coordinate Conversion.vi', b'3D Coordinate Conversion (Array).vi'): (
        "math.geometry.coordinate_conversion_3d", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (1, True, 2304, 'array<f64>', 'axis3_out'),
            (2, True, 2304, 'array<f64>', 'axis2_out'),
            (3, True, 2304, 'array<f64>', 'axis1_out'),
            (8, False, 2048, 'u16', 'conversion_type'),
            (9, False, 2048, 'array<f64>', 'axis3'),
            (10, False, 2048, 'array<f64>', 'axis2'),
            (11, False, 2048, 'array<f64>', 'axis1'),
        )),
    (b'Direction Cosines To Euler Angles.vi', None): (
        "math.geometry.direction_to_euler", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'cluster<"phi":f64,"theta":f64,"psi":f64>', 'euler_angles'),
            (10, False, 2048, 'u16', 'rotation_order'),
            (11, False, 2048, 'array<f64,rank=2>', 'direction_cosines'),
        )),
    (b'Euler Angles To Direction Cosines.vi', None): (
        "math.geometry.euler_to_direction", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<f64,rank=2>', 'direction_cosines'),
            (10, False, 2048, 'u16', 'rotation_order'),
            (11, False, 2048, 'cluster<"phi":f64,"theta":f64,"psi":f64>', 'euler_angles'),
        )),
})

_NI_COORDINATE_VARIANTS = {
    b'2D Cartesian Coordinate Rotation (Array).vi': "labview_array",
    b'2D Cartesian Coordinate Rotation (Scalar).vi': "scalar",
    b'2D Cartesian Coordinate Shift (Array).vi': "labview_array",
    b'2D Cartesian Coordinate Shift (Scalar).vi': "labview_scalar",
    b'3D Cartesian Coordinate Rotation (Direction) (Array).vi': "labview_array",
    b'3D Cartesian Coordinate Rotation (Direction) (Scalar).vi': "labview_scalar",
    b'3D Cartesian Coordinate Rotation (Euler) (Array).vi': "labview_array",
    b'3D Cartesian Coordinate Rotation (Euler) (Scalar).vi': "scalar",
    b'3D Cartesian Coordinate Shift (Array).vi': "labview_array",
    b'3D Cartesian Coordinate Shift (Scalar).vi': "labview_scalar",
    b'3D Coordinate Conversion (Array).vi': "labview_array",
    b'3D Coordinate Conversion (Scalar).vi': "labview_scalar",
    b'Direction Cosines To Euler Angles.vi': "labview_default",
    b'Euler Angles To Direction Cosines.vi': "default",
}

# NI point classification returns a single position code. The centroid has no method selector.
_MATH_BINDINGS[(b'NI_AAL_Geometry.lvlib', b'Analysis', b'geometry.llb')].update({
    (b'Point in Polygon (Array).vi', None): (
        "math.geometry.point_in_polygon", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'array<u16>', 'position'),
            (6, False, 2048, 'f64', 'tolerance'),
            (8, False, 70144, 'array<f64>', 'y'),
            (9, False, 70144, 'array<f64>', 'x'),
            (10, False, 133120, 'array<f64>', 'y_query'),
            (11, False, 133120, 'array<f64>', 'x_query'),
        )),
    (b'Point in Polygon (Scalar).vi', None): (
        "math.geometry.point_in_polygon", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'u16', 'position'),
            (6, False, 2048, 'f64', 'tolerance'),
            (8, False, 70144, 'array<f64>', 'y'),
            (9, False, 70144, 'array<f64>', 'x'),
            (10, False, 2048, 'f64', 'y_query'),
            (11, False, 2048, 'f64', 'x_query'),
        )),
    (b'Point in Polygon.vi', b'Point in Polygon (Scalar).vi'): (
        "math.geometry.point_in_polygon", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (3, True, 2304, 'u16', 'position'),
            (6, False, 2048, 'f64', 'tolerance'),
            (8, False, 70144, 'array<f64>', 'y'),
            (9, False, 70144, 'array<f64>', 'x'),
            (10, False, 2048, 'f64', 'y_query'),
            (11, False, 2048, 'f64', 'x_query'),
        )),
    (b'Polygon Centroid.vi', None): (
        "math.geometry.polygon_centroid", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'f64', 'centroid_y'),
            (3, True, 2304, 'f64', 'centroid_x'),
            (10, False, 70144, 'array<f64>', 'y'),
            (11, False, 70144, 'array<f64>', 'x'),
        )),
})

# The NI intersection returns a closed contour in crossing order.
_MATH_BINDINGS[(b'NI_AAL_Geometry.lvlib', b'Analysis', b'geometry.llb')].update({
    (b'Convex Polygon Intersection.vi', None): (
        "math.geometry.convex_polygon_intersection", 120, 12, (
            (0, True, 2304, 'i32', 'error'),
            (2, True, 2304, 'array<f64>', 'intersection_y'),
            (3, True, 2304, 'array<f64>', 'intersection_x'),
            (8, False, 70144, 'array<f64>', 'y2'),
            (9, False, 70144, 'array<f64>', 'x2'),
            (10, False, 70144, 'array<f64>', 'y1'),
            (11, False, 70144, 'array<f64>', 'x1'),
        )),
})

_NI_GEOMETRY_VARIANTS = {
    b'Contour Line (Scalar).vi': "labview_single",
    b'Contour Line (Array).vi': "labview_multiple",
    b'Contour Line (Number of Heights).vi': "labview_automatic",
    b'Delaunay Triangulation.vi': "labview_default",
    b'Voronoi Diagram.vi': "labview_default",
    b'Convex Polygon Intersection.vi': "labview_default",
    **_NI_COORDINATE_VARIANTS,
    **_NI_ANGLE_VARIANTS,
    b'Point in Polygon (Array).vi': "labview_array",
    b'Point in Polygon (Scalar).vi': "labview_scalar",
    b'Polygon Centroid.vi': "labview_default",
}

# Exact 6fits.llb members. Retain the NI field labels and Enum identity.
_MATH_BINDINGS[(b"NI_AALPro.lvlib", b"Analysis", b"6fits.llb")].update({
    (b'Exponential Fit.vi', None): ("math.fitting.exponential_fit", 264, 16, (
        (0, False, 68096, 'array<f64>', 'y'),
        (4, True, 3328, 'array<f64>', 'best_fit'),
        (5, False, 2048, 'array<f64>', 'x'),
        (6, True, 2304, 'f64', 'amplitude'),
        (7, False, 2048, 'array<f64>', 'weight'),
        (8, True, 2304, 'f64', 'damping'),
        (9, False, 2048, 'f64', 'tolerance'),
        (10, True, 2304, 'f64', 'offset'),
        (11, False, 2048, 'u16', 'method'),
        (12, False, 2048, 'cluster<"amp min":f64,"amp max":f64,"damping min":f64,"damping max":f64,"offset min":f64,"offset max":f64>', 'parameter_bounds'),
        (14, True, 2304, 'f64', 'residue'),
        (15, True, 2304, 'i32', 'error'),
    )),
    (b'Gaussian Peak Fit Coefficients.vi', None): ("math.fitting.gaussian_fit_coefficients", 264, 16, (
        (0, False, 2048, 'array<f64>', 'y'),
        (1, False, 2048, 'cluster<"initial amplitude":f64,"initial center":f64,"initial standard deviation":f64>', 'initial_guess'),
        (4, True, 2304, 'f64', 'amplitude'),
        (5, False, 2048, 'array<f64>', 'x'),
        (6, True, 2304, 'f64', 'center'),
        (7, False, 2048, 'array<f64>', 'weight'),
        (8, True, 2304, 'f64', 'standard_deviation'),
        (9, False, 2048, 'f64', 'tolerance'),
        (11, False, 2048, 'u16', 'method'),
        (15, True, 2304, 'i32', 'error'),
    )),
    (b'Gaussian Peak Fit.vi', None): ("math.fitting.gaussian_peak_fit", 264, 16, (
        (0, False, 68096, 'array<f64>', 'y'),
        (1, False, 2048, 'cluster<"initial amplitude":f64,"initial center":f64,"initial standard deviation":f64,"offset":f64>', 'initial_guess'),
        (3, True, 2304, 'f64', 'offset'),
        (4, True, 3328, 'array<f64>', 'best_fit'),
        (5, False, 2048, 'array<f64>', 'x'),
        (6, True, 2304, 'f64', 'amplitude'),
        (7, False, 2048, 'array<f64>', 'weight'),
        (8, True, 2304, 'f64', 'center'),
        (9, False, 2048, 'f64', 'tolerance'),
        (10, True, 2304, 'f64', 'standard_deviation'),
        (11, False, 2048, 'u16', 'method'),
        (12, False, 2048, 'cluster<"amp min":f64,"amp max":f64,"center min":f64,"center max":f64,"deviation min":f64,"deviation max":f64,"offset min":f64,"offset max":f64>', 'parameter_bounds'),
        (14, True, 2304, 'f64', 'residue'),
        (15, True, 2304, 'i32', 'error'),
    )),
    (b'General Linear Fit.vi', None): ("math.fitting.general_linear_fit", 264, 16, (
        (0, False, 2048, 'array<f64>', 'y'),
        (1, False, 2048, 'enum<"labview.enum.387f645cd16827d1f0cb9c20",u32>', 'covariance_selector'),
        (4, True, 2304, 'array<f64>', 'best_fit'),
        (5, False, 2048, 'array<f64,rank=2>', 'h'),
        (6, True, 2304, 'array<f64>', 'coefficients'),
        (7, False, 68096, 'array<f64>', 'weight'),
        (8, True, 2304, 'array<f64,rank=2>', 'covariance'),
        (9, False, 2048, 'f64', 'tolerance'),
        (10, True, 3335, 'array<f64>', 'weight_out'),
        (11, False, 2048, 'u16', 'method'),
        (13, False, 2048, 'u16', 'algorithm'),
        (14, True, 2304, 'f64', 'residue'),
        (15, True, 2304, 'i32', 'error'),
    )),
    (b'Linear Fit.vi', None): ("math.fitting.linear_fit", 264, 16, (
        (0, False, 68096, 'array<f64>', 'y'),
        (4, True, 3328, 'array<f64>', 'best_fit'),
        (5, False, 2048, 'array<f64>', 'x'),
        (6, True, 2304, 'f64', 'slope'),
        (7, False, 2048, 'array<f64>', 'weight'),
        (8, True, 2304, 'f64', 'intercept'),
        (9, False, 2048, 'f64', 'tolerance'),
        (11, False, 2048, 'u16', 'method'),
        (12, False, 2048, 'cluster<"slope min":f64,"slope max":f64,"intercept min":f64,"intercept max":f64>', 'parameter_bounds'),
        (14, True, 2304, 'f64', 'residue'),
        (15, True, 2304, 'i32', 'error'),
    )),
    (b'Logarithm Fit.vi', None): ("math.fitting.logarithm_fit", 264, 16, (
        (0, False, 68096, 'array<f64>', 'y'),
        (1, False, 2048, 'f64', 'base'),
        (4, True, 3328, 'array<f64>', 'best_fit'),
        (5, False, 2048, 'array<f64>', 'x'),
        (6, True, 2304, 'f64', 'amplitude'),
        (7, False, 2048, 'array<f64>', 'weight'),
        (8, True, 2304, 'f64', 'scale'),
        (9, False, 2048, 'f64', 'tolerance'),
        (11, False, 2048, 'u16', 'method'),
        (12, False, 2048, 'cluster<"amp min":f64,"amp max":f64,"scale min":f64,"scale max":f64>', 'parameter_bounds'),
        (14, True, 2304, 'f64', 'residue'),
        (15, True, 2304, 'i32', 'error'),
    )),
    (b'Power Fit.vi', None): ("math.fitting.power_fit", 264, 16, (
        (0, False, 68096, 'array<f64>', 'y'),
        (4, True, 3328, 'array<f64>', 'best_fit'),
        (5, False, 2048, 'array<f64>', 'x'),
        (6, True, 2304, 'f64', 'amplitude'),
        (7, False, 2048, 'array<f64>', 'weight'),
        (8, True, 2304, 'f64', 'power'),
        (9, False, 2048, 'f64', 'tolerance'),
        (10, True, 2304, 'f64', 'offset'),
        (11, False, 2048, 'u16', 'method'),
        (12, False, 2048, 'cluster<"amp min":f64,"amp max":f64,"power min":f64,"power max":f64,"offset min":f64,"offset max":f64>', 'parameter_bounds'),
        (14, True, 2304, 'f64', 'residue'),
        (15, True, 2304, 'i32', 'error'),
    )),
})

_MATH_BINDINGS.setdefault((b"NI_Gmath.lvlib", b"gmath", b"NumericalOptimization"), {}).update({
    (b'Constrained Nonlinear Curve Fit.vi', b'Nonlinear Curve Fit LM bound.vi'): ("math.fitting.constrained_nonlinear_curve_fit", 264, 16, (
        (0, False, 135168, 'array<f64>', 'y'),
        (1, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_x":array<f64>,"in_data":variant,"in_selector":cluster<"model_function":bool,"gradient":bool>,"out_value":array<f64>,"out_gradient":array<f64,rank=2>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'model_reference'),
        (2, False, 512, 'variant', 'data'),
        (3, True, 256, 'i32', 'number_of_function_calls'),
        (4, True, 2304, 'array<f64>', 'best_fit'),
        (5, False, 133120, 'array<f64>', 'x'),
        (6, True, 3337, 'array<f64>', 'best_fit_parameters'),
        (7, False, 68096, 'array<f64>', 'weight'),
        (8, True, 2304, 'array<f64,rank=2>', 'covariance'),
        (9, False, 70144, 'array<f64>', 'initial_parameters'),
        (10, True, 2304, 'f64', 'residue'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (12, False, 2048, 'cluster<"max iteration":i32,"tolerance":f64>', 'termination'),
        (13, False, 0, 'cluster<"parameter minimum":array<f64>,"parameter maximum":array<f64>>', 'parameter_bounds'),
        (14, False, 0, 'u16', 'method'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
    (b'Nonlinear Curve Fit Intervals.vi', None): ("math.fitting.nonlinear_curve_fit_intervals", 264, 16, (
        (0, False, 2048, 'array<f64>', 'y'),
        (1, False, 2560, 'f64', 'confidence_level'),
        (2, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_x":array<f64>,"in_data":variant,"in_selector":cluster<"model_function":bool,"gradient":bool>,"out_value":array<f64>,"out_gradient":array<f64,rank=2>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'model_reference'),
        (3, False, 2560, 'variant', 'data'),
        (4, True, 2304, 'array<f64>', 'upper_bound'),
        (5, False, 133120, 'array<f64>', 'x'),
        (6, True, 2304, 'array<f64>', 'lower_bound'),
        (7, False, 68096, 'array<f64>', 'weight'),
        (9, False, 133120, 'array<f64>', 'best_fit_parameters'),
        (10, True, 2304, 'array<f64>', 'delta_best_fit_parameters'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
    (b'Nonlinear Curve Fit LM bound.vi', None): ("math.fitting.constrained_nonlinear_curve_fit", 264, 16, (
        (0, False, 135168, 'array<f64>', 'y'),
        (1, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_x":array<f64>,"in_data":variant,"in_selector":cluster<"model_function":bool,"gradient":bool>,"out_value":array<f64>,"out_gradient":array<f64,rank=2>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'model_reference'),
        (2, False, 512, 'variant', 'data'),
        (3, True, 256, 'i32', 'number_of_function_calls'),
        (4, True, 2304, 'array<f64>', 'best_fit'),
        (5, False, 133120, 'array<f64>', 'x'),
        (6, True, 3337, 'array<f64>', 'best_fit_parameters'),
        (7, False, 68096, 'array<f64>', 'weight'),
        (8, True, 2304, 'array<f64,rank=2>', 'covariance'),
        (9, False, 70144, 'array<f64>', 'initial_parameters'),
        (10, True, 2304, 'f64', 'residue'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (12, False, 2048, 'cluster<"max iteration":i32,"tolerance":f64>', 'termination'),
        (13, False, 0, 'cluster<"parameter minimum":array<f64>,"parameter maximum":array<f64>>', 'parameter_bounds'),
        (14, False, 0, 'u16', 'method'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
    (b'Nonlinear Curve Fit LM.vi', None): ("math.fitting.nonlinear_curve_fit", 264, 16, (
        (0, False, 135168, 'array<f64>', 'y'),
        (1, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_x":array<f64>,"in_data":variant,"in_selector":cluster<"model_function":bool,"gradient":bool>,"out_value":array<f64>,"out_gradient":array<f64,rank=2>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'model_reference'),
        (2, False, 2560, 'variant', 'data'),
        (3, True, 2304, 'i32', 'number_of_function_calls'),
        (4, True, 2304, 'array<f64>', 'best_fit'),
        (5, False, 133120, 'array<f64>', 'x'),
        (6, True, 3337, 'array<f64>', 'best_fit_parameters'),
        (7, False, 68096, 'array<f64>', 'weight'),
        (8, True, 2304, 'array<f64,rank=2>', 'covariance'),
        (9, False, 70144, 'array<f64>', 'initial_parameters'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (12, False, 2048, 'cluster<"max iteration":i32,"tolerance":f64>', 'termination'),
        (14, True, 2304, 'f64', 'residue'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
    (b'Nonlinear Curve Fit TRDL bound.vi', None): ("math.fitting.constrained_nonlinear_curve_fit", 264, 16, (
        (0, False, 135168, 'array<f64>', 'y'),
        (1, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_x":array<f64>,"in_data":variant,"in_selector":cluster<"model_function":bool,"gradient":bool>,"out_value":array<f64>,"out_gradient":array<f64,rank=2>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'model_reference'),
        (2, False, 512, 'variant', 'data'),
        (3, True, 2304, 'i32', 'number_of_function_calls'),
        (4, True, 2304, 'array<f64>', 'best_fit'),
        (5, False, 133120, 'array<f64>', 'x'),
        (6, True, 2304, 'array<f64>', 'best_fit_parameters'),
        (7, False, 68096, 'array<f64>', 'weight'),
        (8, True, 2304, 'array<f64,rank=2>', 'covariance'),
        (9, False, 70144, 'array<f64>', 'initial_parameters'),
        (10, True, 2304, 'f64', 'residue'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (12, False, 2048, 'cluster<"max iteration":i32,"tolerance":f64>', 'termination'),
        (13, False, 0, 'cluster<"parameter minimum":array<f64>,"parameter maximum":array<f64>>', 'parameter_bounds'),
        (14, False, 0, 'u16', 'method'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
    (b'Nonlinear Curve Fit.vi', b'Nonlinear Curve Fit LM.vi'): ("math.fitting.nonlinear_curve_fit", 264, 16, (
        (0, False, 135168, 'array<f64>', 'y'),
        (1, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_x":array<f64>,"in_data":variant,"in_selector":cluster<"model_function":bool,"gradient":bool>,"out_value":array<f64>,"out_gradient":array<f64,rank=2>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'model_reference'),
        (2, False, 2560, 'variant', 'data'),
        (3, True, 2304, 'i32', 'number_of_function_calls'),
        (4, True, 2304, 'array<f64>', 'best_fit'),
        (5, False, 133120, 'array<f64>', 'x'),
        (6, True, 3337, 'array<f64>', 'best_fit_parameters'),
        (7, False, 68096, 'array<f64>', 'weight'),
        (8, True, 2304, 'array<f64,rank=2>', 'covariance'),
        (9, False, 70144, 'array<f64>', 'initial_parameters'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (12, False, 2048, 'cluster<"max iteration":i32,"tolerance":f64>', 'termination'),
        (14, True, 2304, 'f64', 'residue'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
    (b'Quadratic Programming AS.vi', None): ("math.optimization.qp.as", 120, 12, (
        (0, True, 3336, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (1, True, 2304, 'array<f64>', 'multipliers'),
        (2, True, 2304, 'f64', 'cost'),
        (3, True, 2304, 'array<f64>', 'minimum'),
        (4, False, 2048, 'cluster<"function tolerance":f64,"parameter tolerance":f64,"max iterations":i32,"max function calls":i32,"gradient tolerance":f64,"max time (sec)":f64>', 'criteria'),
        (5, False, 2560, 'bool', 'warm_start'),
        (6, False, 2048, 'cluster<"D":array<f64,rank=2>,"Imin":array<f64>,"Imax":array<f64>>', 'inequalities'),
        (7, False, 2048, 'array<f64>', 'start'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (9, False, 2048, 'cluster<"A":array<f64,rank=2>,"b":array<f64>>', 'equalities'),
        (10, False, 2048, 'cluster<"Xmin":array<f64>,"Xmax":array<f64>>', 'bounds'),
        (11, False, 2048, 'cluster<"Q":array<f64,rank=2>,"c":array<f64>>', 'objective'),
    )),
    (b'Quadratic Programming IP.vi', None): ("math.optimization.qp.ip", 120, 12, (
        (0, True, 3336, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (1, True, 2304, 'array<f64>', 'multipliers'),
        (2, True, 2304, 'f64', 'cost'),
        (3, True, 2304, 'array<f64>', 'minimum'),
        (4, False, 2048, 'cluster<"function tolerance":f64,"parameter tolerance":f64,"max iterations":i32,"max function calls":i32,"gradient tolerance":f64,"max time (sec)":f64>', 'criteria'),
        (6, False, 2048, 'cluster<"D":array<f64,rank=2>,"Imin":array<f64>,"Imax":array<f64>>', 'inequalities'),
        (7, False, 133120, 'array<f64>', 'start'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (9, False, 2048, 'cluster<"A":array<f64,rank=2>,"b":array<f64>>', 'equalities'),
        (10, False, 2048, 'cluster<"Xmin":array<f64>,"Xmax":array<f64>>', 'bounds'),
        (11, False, 2048, 'cluster<"Q":array<f64,rank=2>,"c":array<f64>>', 'objective'),
    )),
    (b'Quadratic Programming.vi', b'Quadratic Programming IP.vi'): ("math.optimization.qp.ip", 120, 12, (
        (0, True, 3336, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (1, True, 2304, 'array<f64>', 'multipliers'),
        (2, True, 2304, 'f64', 'cost'),
        (3, True, 2304, 'array<f64>', 'minimum'),
        (4, False, 2048, 'cluster<"function tolerance":f64,"parameter tolerance":f64,"max iterations":i32,"max function calls":i32,"gradient tolerance":f64,"max time (sec)":f64>', 'criteria'),
        (6, False, 2048, 'cluster<"D":array<f64,rank=2>,"Imin":array<f64>,"Imax":array<f64>>', 'inequalities'),
        (7, False, 133120, 'array<f64>', 'start'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (9, False, 2048, 'cluster<"A":array<f64,rank=2>,"b":array<f64>>', 'equalities'),
        (10, False, 2048, 'cluster<"Xmin":array<f64>,"Xmax":array<f64>>', 'bounds'),
        (11, False, 2048, 'cluster<"Q":array<f64,rank=2>,"c":array<f64>>', 'objective'),
    )),
    (b'Conjugate Gradient.vi', None): ("math.optimization.unconstrained.conjugate_gradient.reference", 120, 12, (
        (0, True, 3336, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (1, True, 2304, 'i32', 'evaluations'),
        (2, True, 2304, 'f64', 'cost'),
        (3, True, 3339, 'array<f64>', 'minimum'),
        (5, False, 2560, 'variant', 'data'),
        (7, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_data":variant,"in_selector":cluster<"objective_function":bool,"gradient":bool>,"out_value":f64,"out_gradient":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (9, False, 2048, 'cluster<"function tolerance":f64,"parameter tolerance":f64,"max iterations":i32,"max function calls":i32,"gradient tolerance":f64,"max time (sec)":f64>', 'criteria'),
        (10, False, 2048, 'cluster<"gradient method":enum<"labview.enum.5d0222e7b7096ed0cdc67119",u16>,"line minimization":enum<"labview.enum.192e79d4e540410c4e7b7acc",u16>>', 'cg_settings'),
        (11, False, 201216, 'array<f64>', 'start'),
    )),
    (b'Conjugate Gradient formula string.vi', None): ("math.optimization.unconstrained.conjugate_gradient.formula", 120, 12, (
        (0, True, 3336, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (1, True, 2304, 'i32', 'evaluations'),
        (2, True, 2304, 'f64', 'cost'),
        (3, True, 3339, 'array<f64>', 'minimum'),
        (5, False, 135168, 'array<string>', 'variables'),
        (7, False, 135168, 'string', 'formula'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (9, False, 2048, 'cluster<"function tolerance":f64,"parameter tolerance":f64,"max iterations":i32,"max function calls":i32,"gradient tolerance":f64,"max time (sec)":f64>', 'criteria'),
        (10, False, 2048, 'cluster<"gradient method":enum<"labview.enum.5d0222e7b7096ed0cdc67119",u16>,"line minimization":enum<"labview.enum.192e79d4e540410c4e7b7acc",u16>>', 'cg_settings'),
        (11, False, 201216, 'array<f64>', 'start'),
    )),
    (b'Downhill Simplex.vi', None): ("math.optimization.unconstrained.simplex.reference", 120, 12, (
        (0, True, 3336, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (1, True, 2304, 'i32', 'evaluations'),
        (2, True, 2304, 'f64', 'cost'),
        (3, True, 2304, 'array<f64>', 'minimum'),
        (5, False, 2560, 'variant', 'data'),
        (7, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_data":variant,"in_selector":cluster<"objective_function":bool,"gradient":bool>,"out_value":f64,"out_gradient":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (9, False, 2048, 'cluster<"function tolerance":f64,"parameter tolerance":f64,"max iterations":i32,"max function calls":i32,"gradient tolerance":f64,"max time (sec)":f64>', 'criteria'),
        (11, False, 135168, 'array<f64>', 'start'),
    )),
    (b'Downhill simplex formula string.vi', None): ("math.optimization.unconstrained.simplex.formula", 120, 12, (
        (0, True, 3336, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (1, True, 2304, 'i32', 'evaluations'),
        (2, True, 2304, 'f64', 'cost'),
        (3, True, 2304, 'array<f64>', 'minimum'),
        (5, False, 135168, 'array<string>', 'variables'),
        (7, False, 135168, 'string', 'formula'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (9, False, 2048, 'cluster<"function tolerance":f64,"parameter tolerance":f64,"max iterations":i32,"max function calls":i32,"gradient tolerance":f64,"max time (sec)":f64>', 'criteria'),
        (11, False, 135168, 'array<f64>', 'start'),
    )),
    (b'Quasi Newton.vi', None): ("math.optimization.unconstrained.quasi_newton.reference", 120, 12, (
        (0, True, 3336, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (1, True, 2304, 'i32', 'evaluations'),
        (2, True, 2304, 'f64', 'cost'),
        (3, True, 3339, 'array<f64>', 'minimum'),
        (5, False, 2560, 'variant', 'data'),
        (7, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_data":variant,"in_selector":cluster<"objective_function":bool,"gradient":bool>,"out_value":f64,"out_gradient":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (9, False, 2048, 'cluster<"function tolerance":f64,"parameter tolerance":f64,"max iterations":i32,"max function calls":i32,"gradient tolerance":f64,"max time (sec)":f64>', 'criteria'),
        (11, False, 70144, 'array<f64>', 'start'),
    )),
    (b'Quasi Newton formula string.vi', None): ("math.optimization.unconstrained.quasi_newton.formula", 120, 12, (
        (0, True, 3336, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (1, True, 2304, 'i32', 'evaluations'),
        (2, True, 2304, 'f64', 'cost'),
        (3, True, 3339, 'array<f64>', 'minimum'),
        (5, False, 135168, 'array<string>', 'variables'),
        (7, False, 135168, 'string', 'formula'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (9, False, 2048, 'cluster<"function tolerance":f64,"parameter tolerance":f64,"max iterations":i32,"max function calls":i32,"gradient tolerance":f64,"max time (sec)":f64>', 'criteria'),
        (11, False, 70144, 'array<f64>', 'start'),
    )),
    (b'Unconstrained Optimization.vi', b'Quasi Newton.vi'): ("math.optimization.unconstrained.quasi_newton.reference", 120, 12, (
        (0, True, 3336, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (1, True, 2304, 'i32', 'evaluations'),
        (2, True, 2304, 'f64', 'cost'),
        (3, True, 3339, 'array<f64>', 'minimum'),
        (5, False, 2560, 'variant', 'data'),
        (7, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_data":variant,"in_selector":cluster<"objective_function":bool,"gradient":bool>,"out_value":f64,"out_gradient":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (9, False, 2048, 'cluster<"function tolerance":f64,"parameter tolerance":f64,"max iterations":i32,"max function calls":i32,"gradient tolerance":f64,"max time (sec)":f64>', 'criteria'),
        (11, False, 70144, 'array<f64>', 'start'),
    )),
    (b"Nonlinear Curve Fit LM formula string.vi", None): ("math.fitting.nonlinear_curve_fit", 264, 16, (
        (0, False, 135168, 'array<f64>', 'y'),
        (1, False, 70144, 'array<f64>', 'initial_parameters'),
        (4, True, 2304, 'array<f64>', 'best_fit'),
        (5, False, 135168, 'array<f64>', 'x'),
        (6, True, 3329, 'array<f64>', 'best_fit_parameters'),
        (7, False, 68096, 'array<f64>', 'weight'),
        (8, True, 2304, 'array<f64,rank=2>', 'covariance'),
        (9, False, 4608, 'cluster<"model":string,"Parameters":array<string>,"x":string>', 'model_description'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (12, False, 2048, 'cluster<"max iteration":i32,"tolerance":f64>', 'termination'),
        (14, True, 2304, 'f64', 'residue'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})

_MATH_BINDINGS.setdefault((b'NI_Gmath.lvlib', b"gmath", b'NumericalOptimization'), {}).update({
    (b'Constrained Nonlinear Optimization.vi', None): ("math.optimization.constrained", 264, 16, (
        (0, False, 135168, 'array<f64>', 'start'),
        (1, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_data":variant,"in_selector":cluster<"objective_function":bool,"equality_constraint":bool,"inequality_constraint":bool>,"out_value":f64,"out_equalities":array<f64>,"out_inequalities":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (2, False, 2560, 'variant', 'data'),
        (3, True, 2304, 'i32', 'evaluations'),
        (4, True, 2304, 'array<f64>', 'minimum'),
        (5, False, 2048, 'cluster<"X minimum":array<f64>,"X maximum":array<f64>,"inequality constraint minimum":array<f64>,"inequality constraint maximum":array<f64>>', 'bounds'),
        (6, True, 2304, 'f64', 'cost'),
        (9, False, 2560, 'cluster<"inequality constraints":array<f64>,"lagrangian multipliers":array<f64>,"hessian":array<f64,rank=2>>', 'beginning_state'),
        (10, True, 2304, 'cluster<"inequality constraints":array<f64>,"lagrangian multipliers":array<f64>,"hessian":array<f64,rank=2>>', 'ending_state'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (12, False, 2048, 'cluster<"constraint weight":f64,"maximum minor iterations":i32>', 'sqp_settings'),
        (13, False, 2048, 'cluster<"function tolerance":f64,"parameter tolerance":f64,"max iterations":i32,"max function calls":i32,"gradient tolerance":f64,"max time (sec)":f64>', 'criteria'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_AAL_GlobalOptimization.lvlib', b"gmath", b'GlobalOptimization.llb'), {}).update({
    (b'Global Optimization.vi', None): ("math.optimization.global", 264, 16, (
        (0, False, 133120, 'array<f64,rank=2>', 'initial_parameters'),
        (1, False, 4096, 'ref<"connectivity.document.strict",cluster<"in_parameters":array<f64>,"in_data":variant,"in_selector":cluster<"objective_function":bool,"equality_constraint":bool,"inequality_constraint":bool>,"out_value":array<f64>,"out_equalities":array<f64>,"out_inequalities":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (2, False, 2048, 'variant', 'data'),
        (3, True, 2304, 'i32', 'evaluations'),
        (4, True, 2304, 'array<f64>', 'minimum'),
        (5, False, 4096, 'cluster<"Min":array<f64>,"Max":array<f64>>', 'bounds'),
        (6, True, 2304, 'array<f64>', 'cost'),
        (9, False, 2560, 'cluster<"Population":array<cluster<"Parameters":array<f64>,"Objective Functions":array<f64>,"Equality Constraints":array<f64>,"Inequality Constraints":array<f64>>>,"Pareto Indexes":array<i32>>', 'beginning_state'),
        (10, True, 3337, 'cluster<"Population":array<cluster<"Parameters":array<f64>,"Objective Functions":array<f64>,"Equality Constraints":array<f64>,"Inequality Constraints":array<f64>>>,"Pareto Indexes":array<i32>>', 'ending_state'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (12, False, 2048, 'cluster<"population size":i32,"scale factor":f64,"crossover probability":f64,"bound mapping method":u16,"mutation method":u16,"crossover method":u16>', 'evolution'),
        (13, False, 2048, 'cluster<"max iterations":i32,"max function calls":i32,"max time (sec)":f64>', 'criteria'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS[(b"NI_Gmath.lvlib", b"gmath", b"ode.llb")].update({
    (b'ODE Cash Karp 5th Order.vi', None): ("math.ode.cash_karp54", 120, 12, (
        (0, True, 2304, 'i32', 'error'),
        (1, True, 2304, 'u32', 'ticks'),
        (2, True, 2304, 'array<f64,rank=2>', 'values'),
        (3, True, 2304, 'array<f64>', 'times'),
        (4, False, 68096, 'array<string>', 'equations'),
        (5, False, 68096, 'array<string>', 'variables'),
        (6, False, 68096, 'string', 'time'),
        (7, False, 2560, 'f64', 'time_start'),
        (8, False, 2048, 'f64', 'accuracy'),
        (9, False, 68096, 'array<f64>', 'initial_values'),
        (10, False, 2560, 'f64', 'step'),
        (11, False, 2560, 'f64', 'time_end'),
    )),
    (b'ODE Euler Method.vi', None): ("math.ode.euler", 168, 11, (
        (0, False, 2560, 'f64', 'time_end'),
        (1, False, 2560, 'f64', 'time_start'),
        (2, False, 2048, 'f64', 'step'),
        (3, False, 68096, 'array<f64>', 'initial_values'),
        (4, False, 68096, 'string', 'time'),
        (5, False, 68096, 'array<string>', 'variables'),
        (6, True, 2304, 'array<f64>', 'times'),
        (7, True, 2304, 'array<f64,rank=2>', 'values'),
        (8, False, 68096, 'array<string>', 'equations'),
        (9, True, 2304, 'u32', 'ticks'),
        (10, True, 2304, 'i32', 'error'),
    )),
    (b'ODE Runge Kutta 4th Order.vi', None): ("math.ode.rk4", 168, 11, (
        (0, False, 2560, 'f64', 'time_end'),
        (1, False, 2560, 'f64', 'time_start'),
        (2, False, 2048, 'f64', 'step'),
        (3, False, 68096, 'array<f64>', 'initial_values'),
        (4, False, 68096, 'string', 'time'),
        (5, False, 68096, 'array<string>', 'variables'),
        (6, True, 2304, 'array<f64>', 'times'),
        (7, True, 2304, 'array<f64,rank=2>', 'values'),
        (8, False, 68096, 'array<string>', 'equations'),
        (9, True, 2304, 'u32', 'ticks'),
        (10, True, 2304, 'i32', 'error'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_DAE.lvlib', b"gmath", b'dae.llb'), {}).update({
    (b'DAE Radau 5th Order (Formula).vi', None): ("math.dae.radau_iia5", 120, 12, (
        (0, True, 3336, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (1, True, 2304, 'array<f64,rank=2>', 'derivatives'),
        (2, True, 2304, 'array<f64,rank=2>', 'values'),
        (3, True, 2304, 'array<f64>', 'times'),
        (7, False, 2560, 'cluster<"F(X,X\',t)":array<string>,"X":array<string>,"X\'":array<string>,"time":string>', 'residual'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (9, False, 2048, 'cluster<"initial time":f64,"final time":f64,"Absolute Tolerance":array<f64>,"Relative Tolerance":array<f64>,"minimum time step":f64,"maximum time step":f64,"initial time step":f64>', 'parameters'),
        (10, False, 133120, 'array<f64>', 'initial_derivatives'),
        (11, False, 133120, 'array<f64>', 'initial_values'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_DAE.lvlib', b"gmath", b'dae.llb'), {}).update({
    (b'DAE Radau 5th Order (VIRef).vi', None): ("math.dae.radau_iia5.reference", 120, 12, (
        (0, True, 3336, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (1, True, 2304, 'array<f64,rank=2>', 'derivatives'),
        (2, True, 2304, 'array<f64,rank=2>', 'values'),
        (3, True, 2304, 'array<f64>', 'times'),
        (5, False, 2048, 'variant', 'data'),
        (7, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_X":array<f64>,"in_dX":array<f64>,"in_data":variant,"out_residual":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (9, False, 2048, 'cluster<"initial time":f64,"final time":f64,"Absolute Tolerance":array<f64>,"Relative Tolerance":array<f64>,"minimum time step":f64,"maximum time step":f64,"initial time step":f64>', 'parameters'),
        (10, False, 133120, 'array<f64>', 'initial_derivatives'),
        (11, False, 133120, 'array<f64>', 'initial_values'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_DAE.lvlib', b"gmath", b'dae.llb'), {}).update({
    (b'DAE Radau 5th Order.vi', b'DAE Radau 5th Order (VIRef).vi'): ("math.dae.radau_iia5.reference", 120, 12, (
        (0, True, 3336, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (1, True, 2304, 'array<f64,rank=2>', 'derivatives'),
        (2, True, 2304, 'array<f64,rank=2>', 'values'),
        (3, True, 2304, 'array<f64>', 'times'),
        (5, False, 2048, 'variant', 'data'),
        (7, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_X":array<f64>,"in_dX":array<f64>,"in_data":variant,"out_residual":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (9, False, 2048, 'cluster<"initial time":f64,"final time":f64,"Absolute Tolerance":array<f64>,"Relative Tolerance":array<f64>,"minimum time step":f64,"maximum time step":f64,"initial time step":f64>', 'parameters'),
        (10, False, 133120, 'array<f64>', 'initial_derivatives'),
        (11, False, 133120, 'array<f64>', 'initial_values'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_Gmath.lvlib', b"gmath", b'ode.llb'), {}).update({
    (b'ODE Solver.vi', b'ODE Solver main.vi'): ("math.ode.solve.reference", 120, 12, (
        (0, True, 2304, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (2, True, 2304, 'array<f64,rank=2>', 'values'),
        (3, True, 2304, 'array<f64>', 'times'),
        (5, False, 2048, 'variant', 'data'),
        (7, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_X":array<f64>,"in_data":variant,"out_dX":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (10, False, 2048, 'cluster<"Initial Time":f64,"Final Time":f64,"Time Step":f64,"Absolute Tolerance":f64,"Relative Tolerance":f64,"Continuous Solver":enum<"labview.enum.daa581c3960541ca5745b94d",u16>,"Discrete Time Step":f64,"Minimum Time Step":f64,"Maximum Time Step":f64,"Initial Time Step":f64>', 'parameters'),
        (11, False, 133120, 'array<f64>', 'initial_values'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_Gmath.lvlib', b"gmath", b'ode.llb'), {}).update({
    (b'ODE Solver formula string.vi', None): ("math.ode.solve", 120, 12, (
        (0, True, 2304, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (2, True, 2304, 'array<f64,rank=2>', 'values'),
        (3, True, 2304, 'array<f64>', 'times'),
        (7, False, 2560, 'cluster<"F(X,t)":array<string>,"X":array<string>,"time":string>', 'rhs'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (10, False, 2048, 'cluster<"Initial Time":f64,"Final Time":f64,"Time Step":f64,"Absolute Tolerance":f64,"Relative Tolerance":f64,"Continuous Solver":enum<"labview.enum.daa581c3960541ca5745b94d",u16>,"Discrete Time Step":f64,"Minimum Time Step":f64,"Maximum Time Step":f64,"Initial Time Step":f64>', 'parameters'),
        (11, False, 133120, 'array<f64>', 'initial_values'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_Gmath.lvlib', b"gmath", b'ode.llb'), {}).update({
    (b'ODE Solver main.vi', None): ("math.ode.solve.reference", 120, 12, (
        (0, True, 2304, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
        (2, True, 2304, 'array<f64,rank=2>', 'values'),
        (3, True, 2304, 'array<f64>', 'times'),
        (5, False, 2048, 'variant', 'data'),
        (7, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_X":array<f64>,"in_data":variant,"out_dX":array<f64>,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (8, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (10, False, 2048, 'cluster<"Initial Time":f64,"Final Time":f64,"Time Step":f64,"Absolute Tolerance":f64,"Relative Tolerance":f64,"Continuous Solver":enum<"labview.enum.daa581c3960541ca5745b94d",u16>,"Discrete Time Step":f64,"Minimum Time Step":f64,"Maximum Time Step":f64,"Initial Time Step":f64>', 'parameters'),
        (11, False, 133120, 'array<f64>', 'initial_values'),
    )),
})
_PDE_HEAT1D = 'cluster<"schema_heat1d":i32,"profile":string,"family":i32,"k":f64,"a":f64,"equation_defined":bool,"source":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"domain":cluster<"defined":bool,"geometry":i32,"X":cluster<"start":f64,"end":f64,"count":i32>,"Y":cluster<"start":f64,"end":f64,"count":i32>,"T":cluster<"start":f64,"end":f64,"count":i32>,"boundary_points":array<cluster<"X":f64,"Y":f64>>,"grid_points":array<cluster<"X":f64,"Y":f64>>,"triangles":array<cluster<"A":i32,"B":i32,"C":i32>>,"mesh_boundary":array<i32>,"point_mapping":array<i32>,"input_points":array<cluster<"X":f64,"Y":f64>>,"grid_points_provided":bool,"remapped":bool,"grid_factor":f64,"revision":u64>,"boundaries":array<cluster<"defined":bool,"type":i32,"field":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>>>,"initial_value":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"initial_derivative":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"settings":cluster<"maximum_bytes":u64,"maximum_iterations":i32,"tolerance":f64,"mean_constraint":bool,"mean_value":f64>,"generation":u64>'
_PDE_HEAT2D = 'cluster<"schema_heat2d":i32,"profile":string,"family":i32,"k":f64,"a":f64,"equation_defined":bool,"source":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"domain":cluster<"defined":bool,"geometry":i32,"X":cluster<"start":f64,"end":f64,"count":i32>,"Y":cluster<"start":f64,"end":f64,"count":i32>,"T":cluster<"start":f64,"end":f64,"count":i32>,"boundary_points":array<cluster<"X":f64,"Y":f64>>,"grid_points":array<cluster<"X":f64,"Y":f64>>,"triangles":array<cluster<"A":i32,"B":i32,"C":i32>>,"mesh_boundary":array<i32>,"point_mapping":array<i32>,"input_points":array<cluster<"X":f64,"Y":f64>>,"grid_points_provided":bool,"remapped":bool,"grid_factor":f64,"revision":u64>,"boundaries":array<cluster<"defined":bool,"type":i32,"field":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>>>,"initial_value":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"initial_derivative":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"settings":cluster<"maximum_bytes":u64,"maximum_iterations":i32,"tolerance":f64,"mean_constraint":bool,"mean_value":f64>,"generation":u64>'
_PDE_HELMHOLTZ2D = 'cluster<"schema_helmholtz2d":i32,"profile":string,"family":i32,"k":f64,"a":f64,"equation_defined":bool,"source":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"domain":cluster<"defined":bool,"geometry":i32,"X":cluster<"start":f64,"end":f64,"count":i32>,"Y":cluster<"start":f64,"end":f64,"count":i32>,"T":cluster<"start":f64,"end":f64,"count":i32>,"boundary_points":array<cluster<"X":f64,"Y":f64>>,"grid_points":array<cluster<"X":f64,"Y":f64>>,"triangles":array<cluster<"A":i32,"B":i32,"C":i32>>,"mesh_boundary":array<i32>,"point_mapping":array<i32>,"input_points":array<cluster<"X":f64,"Y":f64>>,"grid_points_provided":bool,"remapped":bool,"grid_factor":f64,"revision":u64>,"boundaries":array<cluster<"defined":bool,"type":i32,"field":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>>>,"initial_value":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"initial_derivative":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"settings":cluster<"maximum_bytes":u64,"maximum_iterations":i32,"tolerance":f64,"mean_constraint":bool,"mean_value":f64>,"generation":u64>'
_PDE_WAVE1D = 'cluster<"schema_wave1d":i32,"profile":string,"family":i32,"k":f64,"a":f64,"equation_defined":bool,"source":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"domain":cluster<"defined":bool,"geometry":i32,"X":cluster<"start":f64,"end":f64,"count":i32>,"Y":cluster<"start":f64,"end":f64,"count":i32>,"T":cluster<"start":f64,"end":f64,"count":i32>,"boundary_points":array<cluster<"X":f64,"Y":f64>>,"grid_points":array<cluster<"X":f64,"Y":f64>>,"triangles":array<cluster<"A":i32,"B":i32,"C":i32>>,"mesh_boundary":array<i32>,"point_mapping":array<i32>,"input_points":array<cluster<"X":f64,"Y":f64>>,"grid_points_provided":bool,"remapped":bool,"grid_factor":f64,"revision":u64>,"boundaries":array<cluster<"defined":bool,"type":i32,"field":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>>>,"initial_value":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"initial_derivative":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"settings":cluster<"maximum_bytes":u64,"maximum_iterations":i32,"tolerance":f64,"mean_constraint":bool,"mean_value":f64>,"generation":u64>'
_PDE_WAVE2D = 'cluster<"schema_wave2d":i32,"profile":string,"family":i32,"k":f64,"a":f64,"equation_defined":bool,"source":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"domain":cluster<"defined":bool,"geometry":i32,"X":cluster<"start":f64,"end":f64,"count":i32>,"Y":cluster<"start":f64,"end":f64,"count":i32>,"T":cluster<"start":f64,"end":f64,"count":i32>,"boundary_points":array<cluster<"X":f64,"Y":f64>>,"grid_points":array<cluster<"X":f64,"Y":f64>>,"triangles":array<cluster<"A":i32,"B":i32,"C":i32>>,"mesh_boundary":array<i32>,"point_mapping":array<i32>,"input_points":array<cluster<"X":f64,"Y":f64>>,"grid_points_provided":bool,"remapped":bool,"grid_factor":f64,"revision":u64>,"boundaries":array<cluster<"defined":bool,"type":i32,"field":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>>>,"initial_value":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"initial_derivative":cluster<"defined":bool,"mode":i32,"shape":array<i32>,"values":array<f64>,"function":ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>,"data":variant,"mesh_revision":u64,"point_indices":array<i32>>,"settings":cluster<"maximum_bytes":u64,"maximum_iterations":i32,"tolerance":f64,"mean_constraint":bool,"mean_value":f64>,"generation":u64>'
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Heat PDE Domain.vi', None): ("math.pde.define_domain.heat1d", 264, 16, (
        (0, False, 2560, _PDE_HEAT1D, 'pde_in'),
        (4, True, 3328, _PDE_HEAT1D, 'pde_out'),
        (5, False, 2048, 'cluster<"initial t":f64,"final t":f64,"# of t-points":i32>', 'axis_t'),
        (7, False, 2048, 'cluster<"start x":f64,"end x":f64,"# of x-points":i32>', 'axis_x'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Wave PDE Domain.vi', None): ("math.pde.define_domain.wave1d", 264, 16, (
        (0, False, 2560, _PDE_WAVE1D, 'pde_in'),
        (4, True, 3328, _PDE_WAVE1D, 'pde_out'),
        (5, False, 2048, 'cluster<"initial t":f64,"final t":f64,"# of t-points":i32>', 'axis_t'),
        (7, False, 2048, 'cluster<"start x":f64,"end x":f64,"# of x-points":i32>', 'axis_x'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Heat PDE Domain (Rect).vi', None): ("math.pde.define_domain.heat2d", 264, 16, (
        (0, False, 2560, _PDE_HEAT2D, 'pde_in'),
        (4, True, 3328, _PDE_HEAT2D, 'pde_out'),
        (5, False, 2048, 'cluster<"initial t":f64,"final t":f64,"# of t-points":i32>', 'axis_t'),
        (7, False, 2048, 'cluster<"start x":f64,"end x":f64,"# of x-points":i32>', 'axis_x'),
        (9, False, 2048, 'cluster<"start y":f64,"end y":f64,"# of y-points":i32>', 'axis_y'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Helmholtz PDE Domain (Polygon).vi', None): ("math.pde.define_domain.helmholtz2d.polygon", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (1, False, 2048, 'f64', 'grid_factor'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (5, False, 133120, 'array<cluster<"X":f64,"Y":f64>>', 'boundary_points'),
        (7, False, 133120, 'array<cluster<"X":f64,"Y":f64>>', 'grid_points'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Helmholtz PDE Domain (Rect).vi', None): ("math.pde.define_domain.helmholtz2d.rectangle", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (5, False, 2048, 'cluster<"start x":f64,"end x":f64,"# of x-points":i32>', 'axis_x'),
        (7, False, 2048, 'cluster<"start y":f64,"end y":f64,"# of y-points":i32>', 'axis_y'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Wave PDE Domain (Rect).vi', None): ("math.pde.define_domain.wave2d", 264, 16, (
        (0, False, 2560, _PDE_WAVE2D, 'pde_in'),
        (4, True, 3328, _PDE_WAVE2D, 'pde_out'),
        (5, False, 2048, 'cluster<"initial t":f64,"final t":f64,"# of t-points":i32>', 'axis_t'),
        (7, False, 2048, 'cluster<"start x":f64,"end x":f64,"# of x-points":i32>', 'axis_x'),
        (9, False, 2048, 'cluster<"start y":f64,"end y":f64,"# of y-points":i32>', 'axis_y'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define PDE Domain.vi', b'Define 2D Helmholtz PDE Domain (Rect).vi'): ("math.pde.define_domain.helmholtz2d.rectangle", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (5, False, 2048, 'cluster<"start x":f64,"end x":f64,"# of x-points":i32>', 'axis_x'),
        (7, False, 2048, 'cluster<"start y":f64,"end y":f64,"# of y-points":i32>', 'axis_y'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Heat PDE (Numeric).vi', None): ("math.pde.define_equation.heat1d.numeric", 264, 16, (
        (0, False, 2560, _PDE_HEAT1D, 'pde_in'),
        (4, True, 3328, _PDE_HEAT1D, 'pde_out'),
        (5, False, 133120, 'array<f64,rank=2>', 'source'),
        (7, False, 2048, 'f64', 'k'),
        (9, False, 2048, 'f64', 'a'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Heat PDE (VIRef).vi', None): ("math.pde.define_equation.heat1d.reference", 264, 16, (
        (0, False, 2560, _PDE_HEAT1D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_HEAT1D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (7, False, 2048, 'f64', 'k'),
        (9, False, 2048, 'f64', 'a'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Wave PDE (Numeric).vi', None): ("math.pde.define_equation.wave1d.numeric", 264, 16, (
        (0, False, 2560, _PDE_WAVE1D, 'pde_in'),
        (4, True, 3328, _PDE_WAVE1D, 'pde_out'),
        (5, False, 133120, 'array<f64,rank=2>', 'source'),
        (7, False, 2048, 'f64', 'k'),
        (9, False, 2048, 'f64', 'a'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Wave PDE (VIRef).vi', None): ("math.pde.define_equation.wave1d.reference", 264, 16, (
        (0, False, 2560, _PDE_WAVE1D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_WAVE1D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (7, False, 2048, 'f64', 'k'),
        (9, False, 2048, 'f64', 'a'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Heat PDE (Numeric).vi', None): ("math.pde.define_equation.heat2d.numeric", 264, 16, (
        (0, False, 2560, _PDE_HEAT2D, 'pde_in'),
        (4, True, 3328, _PDE_HEAT2D, 'pde_out'),
        (5, False, 133120, 'array<f64,rank=3>', 'source'),
        (7, False, 2048, 'f64', 'k'),
        (9, False, 2048, 'f64', 'a'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Heat PDE (VIRef).vi', None): ("math.pde.define_equation.heat2d.reference", 264, 16, (
        (0, False, 2560, _PDE_HEAT2D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_HEAT2D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (7, False, 2048, 'f64', 'k'),
        (9, False, 2048, 'f64', 'a'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Helmholtz PDE (Numeric).vi', None): ("math.pde.define_equation.helmholtz2d.numeric", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (5, False, 133120, 'array<f64,rank=2>', 'source'),
        (7, False, 2048, 'f64', 'k'),
        (9, False, 2048, 'f64', 'a'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Helmholtz PDE (VIRef).vi', None): ("math.pde.define_equation.helmholtz2d.reference", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (7, False, 2048, 'f64', 'k'),
        (9, False, 2048, 'f64', 'a'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Wave PDE (Numeric).vi', None): ("math.pde.define_equation.wave2d.numeric", 264, 16, (
        (0, False, 2560, _PDE_WAVE2D, 'pde_in'),
        (4, True, 3328, _PDE_WAVE2D, 'pde_out'),
        (5, False, 133120, 'array<f64,rank=3>', 'source'),
        (7, False, 2048, 'f64', 'k'),
        (9, False, 2048, 'f64', 'a'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Wave PDE (VIRef).vi', None): ("math.pde.define_equation.wave2d.reference", 264, 16, (
        (0, False, 2560, _PDE_WAVE2D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_WAVE2D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (7, False, 2048, 'f64', 'k'),
        (9, False, 2048, 'f64', 'a'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define PDE.vi', b'Define 2D Helmholtz PDE (Numeric).vi'): ("math.pde.define_equation.helmholtz2d.numeric", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (5, False, 133120, 'array<f64,rank=2>', 'source'),
        (7, False, 2048, 'f64', 'k'),
        (9, False, 2048, 'f64', 'a'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Heat PDE BC (Numeric).vi', None): ("math.pde.define_boundary.heat1d.numeric", 264, 16, (
        (0, False, 2560, _PDE_HEAT1D, 'pde_in'),
        (4, True, 3328, _PDE_HEAT1D, 'pde_out'),
        (5, False, 133120, 'array<f64>', 'boundary_condition'),
        (7, False, 2048, 'i32', 'type'),
        (9, False, 2048, 'i32', 'position'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Heat PDE BC (VIRef).vi', None): ("math.pde.define_boundary.heat1d.reference", 264, 16, (
        (0, False, 2560, _PDE_HEAT1D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_HEAT1D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (7, False, 2048, 'i32', 'type'),
        (9, False, 2048, 'i32', 'position'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Wave PDE BC (Numeric).vi', None): ("math.pde.define_boundary.wave1d.numeric", 264, 16, (
        (0, False, 2560, _PDE_WAVE1D, 'pde_in'),
        (4, True, 3328, _PDE_WAVE1D, 'pde_out'),
        (5, False, 133120, 'array<f64>', 'boundary_condition'),
        (7, False, 2048, 'i32', 'type'),
        (9, False, 2048, 'i32', 'position'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Wave PDE BC (VIRef).vi', None): ("math.pde.define_boundary.wave1d.reference", 264, 16, (
        (0, False, 2560, _PDE_WAVE1D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_WAVE1D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (7, False, 2048, 'i32', 'type'),
        (9, False, 2048, 'i32', 'position'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Heat PDE BC (Numeric).vi', None): ("math.pde.define_boundary.heat2d.numeric", 264, 16, (
        (0, False, 2560, _PDE_HEAT2D, 'pde_in'),
        (4, True, 3328, _PDE_HEAT2D, 'pde_out'),
        (5, False, 133120, 'array<f64,rank=2>', 'boundary_condition'),
        (7, False, 2048, 'i32', 'type'),
        (9, False, 2048, 'i32', 'position'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Heat PDE BC (VIRef).vi', None): ("math.pde.define_boundary.heat2d.reference", 264, 16, (
        (0, False, 2560, _PDE_HEAT2D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_HEAT2D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (7, False, 2048, 'i32', 'type'),
        (9, False, 2048, 'i32', 'position'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Helmholtz PDE BC (Numeric).vi', None): ("math.pde.define_boundary.helmholtz2d.rectangle.numeric", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (5, False, 133120, 'array<f64>', 'boundary_condition'),
        (7, False, 2048, 'i32', 'type'),
        (9, False, 2048, 'i32', 'position'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Helmholtz PDE BC (VIRef).vi', None): ("math.pde.define_boundary.helmholtz2d.rectangle.reference", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (7, False, 2048, 'i32', 'type'),
        (9, False, 2048, 'i32', 'position'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Wave PDE BC (Numeric).vi', None): ("math.pde.define_boundary.wave2d.numeric", 264, 16, (
        (0, False, 2560, _PDE_WAVE2D, 'pde_in'),
        (4, True, 3328, _PDE_WAVE2D, 'pde_out'),
        (5, False, 133120, 'array<f64,rank=2>', 'boundary_condition'),
        (7, False, 2048, 'i32', 'type'),
        (9, False, 2048, 'i32', 'position'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Wave PDE BC (VIRef).vi', None): ("math.pde.define_boundary.wave2d.reference", 264, 16, (
        (0, False, 2560, _PDE_WAVE2D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_WAVE2D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (7, False, 2048, 'i32', 'type'),
        (9, False, 2048, 'i32', 'position'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define PDE Boundary Condition.vi', b'Define 2D Helmholtz PDE BC (Numeric).vi'): ("math.pde.define_boundary.helmholtz2d.rectangle.numeric", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (5, False, 133120, 'array<f64>', 'boundary_condition'),
        (7, False, 2048, 'i32', 'type'),
        (9, False, 2048, 'i32', 'position'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Heat PDE IC (Numeric).vi', None): ("math.pde.define_initial.heat1d.numeric", 264, 16, (
        (0, False, 2560, _PDE_HEAT1D, 'pde_in'),
        (4, True, 3328, _PDE_HEAT1D, 'pde_out'),
        (5, False, 133120, 'array<f64>', 'initial_condition'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Heat PDE IC (VIRef).vi', None): ("math.pde.define_initial.heat1d.reference", 264, 16, (
        (0, False, 2560, _PDE_HEAT1D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_HEAT1D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Wave PDE IC (Numeric).vi', None): ("math.pde.define_initial.wave1d.numeric", 264, 16, (
        (0, False, 2560, _PDE_WAVE1D, 'pde_in'),
        (4, True, 3328, _PDE_WAVE1D, 'pde_out'),
        (5, False, 133120, 'array<f64>', 'initial_condition'),
        (7, False, 2048, 'i32', 'type'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 1D Wave PDE IC (VIRef).vi', None): ("math.pde.define_initial.wave1d.reference", 264, 16, (
        (0, False, 2560, _PDE_WAVE1D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_WAVE1D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (7, False, 2048, 'i32', 'type'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Heat PDE IC (Numeric).vi', None): ("math.pde.define_initial.heat2d.numeric", 264, 16, (
        (0, False, 2560, _PDE_HEAT2D, 'pde_in'),
        (4, True, 3328, _PDE_HEAT2D, 'pde_out'),
        (5, False, 133120, 'array<f64,rank=2>', 'initial_condition'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Heat PDE IC (VIRef).vi', None): ("math.pde.define_initial.heat2d.reference", 264, 16, (
        (0, False, 2560, _PDE_HEAT2D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_HEAT2D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Wave PDE IC (Numeric).vi', None): ("math.pde.define_initial.wave2d.numeric", 264, 16, (
        (0, False, 2560, _PDE_WAVE2D, 'pde_in'),
        (4, True, 3328, _PDE_WAVE2D, 'pde_out'),
        (5, False, 133120, 'array<f64,rank=2>', 'initial_condition'),
        (7, False, 2048, 'i32', 'type'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define 2D Wave PDE IC (VIRef).vi', None): ("math.pde.define_initial.wave2d.reference", 264, 16, (
        (0, False, 2560, _PDE_WAVE2D, 'pde_in'),
        (1, False, 2560, 'variant', 'data'),
        (4, True, 3328, _PDE_WAVE2D, 'pde_out'),
        (5, False, 2048, 'ref<"connectivity.document.strict",cluster<"in_t":f64,"in_x":f64,"in_y":f64,"in_data":variant,"out_value":f64,"out_diagnostic":cluster<"status":bool,"code":i32,"source":string>>>', 'function'),
        (7, False, 2048, 'i32', 'type'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'Define PDE Initial Condition.vi', b'Define 1D Heat PDE IC (Numeric).vi'): ("math.pde.define_initial.heat1d.numeric", 264, 16, (
        (0, False, 2560, _PDE_HEAT1D, 'pde_in'),
        (4, True, 3328, _PDE_HEAT1D, 'pde_out'),
        (5, False, 133120, 'array<f64>', 'initial_condition'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'1D Heat PDE Solver.vi', None): ("math.pde.solve.heat1d", 264, 16, (
        (0, False, 2560, _PDE_HEAT1D, 'pde_in'),
        (4, True, 3328, _PDE_HEAT1D, 'pde_out'),
        (6, True, 2304, 'array<f64,rank=2>', 'values'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'1D Wave PDE Solver.vi', None): ("math.pde.solve.wave1d", 264, 16, (
        (0, False, 2560, _PDE_WAVE1D, 'pde_in'),
        (4, True, 3328, _PDE_WAVE1D, 'pde_out'),
        (6, True, 2304, 'array<f64,rank=2>', 'values'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'2D Heat PDE Solver (Rect Domain).vi', None): ("math.pde.solve.heat2d", 264, 16, (
        (0, False, 2560, _PDE_HEAT2D, 'pde_in'),
        (4, True, 3328, _PDE_HEAT2D, 'pde_out'),
        (6, True, 2304, 'array<f64,rank=3>', 'values'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'2D Helmholtz PDE Solver (Polygon Domain).vi', None): ("math.pde.solve.helmholtz2d.polygon", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (6, True, 2304, 'array<f64>', 'values'),
        (8, True, 2304, 'array<cluster<"X":f64,"Y":f64>>', 'grid_points'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'2D Helmholtz PDE Solver (Rect Domain).vi', None): ("math.pde.solve.helmholtz2d.rectangle", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (6, True, 2304, 'array<f64,rank=2>', 'values'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'2D Wave PDE Solver (Rect Domain).vi', None): ("math.pde.solve.wave2d", 264, 16, (
        (0, False, 2560, _PDE_WAVE2D, 'pde_in'),
        (4, True, 3328, _PDE_WAVE2D, 'pde_out'),
        (6, True, 2304, 'array<f64,rank=3>', 'values'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'PDE Solver.vi', b'2D Helmholtz PDE Solver (Rect Domain).vi'): ("math.pde.solve.helmholtz2d.rectangle", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (6, True, 2304, 'array<f64,rank=2>', 'values'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'1D Heat PDE Rendering.vi', None): ("math.pde.render.heat1d", 264, 16, (
        (0, False, 2560, _PDE_HEAT1D, 'pde_in'),
        (4, True, 3328, _PDE_HEAT1D, 'pde_out'),
        (5, False, 68096, 'array<f64,rank=2>', 'values'),
        (6, True, 3333, 'array<f64,rank=2>', 'pde_plot'),
        (8, True, 2304, 'cluster<"Offset":f64,"Multiplier":f64>', 'x_scale'),
        (10, True, 2304, 'cluster<"Offset":f64,"Multiplier":f64>', 'y_scale'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'1D Wave PDE Rendering.vi', None): ("math.pde.render.wave1d", 264, 16, (
        (0, False, 2560, _PDE_WAVE1D, 'pde_in'),
        (4, True, 3328, _PDE_WAVE1D, 'pde_out'),
        (5, False, 68096, 'array<f64,rank=2>', 'values'),
        (6, True, 3333, 'array<f64,rank=2>', 'pde_plot'),
        (8, True, 2304, 'cluster<"Offset":f64,"Multiplier":f64>', 'x_scale'),
        (10, True, 2304, 'cluster<"Offset":f64,"Multiplier":f64>', 'y_scale'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'2D Heat PDE Rendering (Rect Domain).vi', None): ("math.pde.render.heat2d", 264, 16, (
        (0, False, 2560, _PDE_HEAT2D, 'pde_in'),
        (4, True, 3328, _PDE_HEAT2D, 'pde_out'),
        (5, False, 133120, 'array<f64,rank=3>', 'values'),
        (6, True, 2304, 'array<f64,rank=2>', 'pde_plot'),
        (7, False, 2048, 'i32', 'index'),
        (8, True, 2304, 'cluster<"Offset":f64,"Multiplier":f64>', 'x_scale'),
        (10, True, 2304, 'cluster<"Offset":f64,"Multiplier":f64>', 'y_scale'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'2D Helmholtz PDE Rendering (Rect Domain).vi', None): ("math.pde.render.helmholtz2d.rectangle", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (5, False, 68096, 'array<f64,rank=2>', 'values'),
        (6, True, 3333, 'array<f64,rank=2>', 'pde_plot'),
        (8, True, 2304, 'cluster<"Offset":f64,"Multiplier":f64>', 'x_scale'),
        (10, True, 2304, 'cluster<"Offset":f64,"Multiplier":f64>', 'y_scale'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'2D Wave PDE Rendering (Rect Domain).vi', None): ("math.pde.render.wave2d", 264, 16, (
        (0, False, 2560, _PDE_WAVE2D, 'pde_in'),
        (4, True, 3328, _PDE_WAVE2D, 'pde_out'),
        (5, False, 133120, 'array<f64,rank=3>', 'values'),
        (6, True, 2304, 'array<f64,rank=2>', 'pde_plot'),
        (7, False, 2048, 'i32', 'index'),
        (8, True, 2304, 'cluster<"Offset":f64,"Multiplier":f64>', 'x_scale'),
        (10, True, 2304, 'cluster<"Offset":f64,"Multiplier":f64>', 'y_scale'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'PDE Rendering.vi', b'2D Helmholtz PDE Rendering (Rect Domain).vi'): ("math.pde.render.helmholtz2d.rectangle", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (5, False, 68096, 'array<f64,rank=2>', 'values'),
        (6, True, 3333, 'array<f64,rank=2>', 'pde_plot'),
        (8, True, 2304, 'cluster<"Offset":f64,"Multiplier":f64>', 'x_scale'),
        (10, True, 2304, 'cluster<"Offset":f64,"Multiplier":f64>', 'y_scale'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
_MATH_BINDINGS.setdefault((b'NI_PDE.lvlib', b"gmath", b'pde.llb'), {}).update({
    (b'2D Helmholtz PDE Rendering (Polygon Domain).vi', None): ("math.pde.render.helmholtz2d.polygon", 264, 16, (
        (0, False, 2560, _PDE_HELMHOLTZ2D, 'pde_in'),
        (1, False, 2048, 'i32', 'plot_style'),
        (4, True, 3328, _PDE_HELMHOLTZ2D, 'pde_out'),
        (5, False, 133120, 'array<f64>', 'values'),
        (6, True, 2304, 'ref<"graphics.scene3d">', 'pde_plot'),
        (7, False, 133120, 'array<cluster<"X":f64,"Y":f64>>', 'grid_points'),
        (8, True, 2304, 'array<cluster<"X":array<f64>,"U(x, y)":array<f64>>>', 'triangulation_plot'),
        (11, False, 2560, 'cluster<"status":bool,"code":i32,"source":string>', 'error_in'),
        (15, True, 3339, 'cluster<"status":bool,"code":i32,"source":string>', 'error_out'),
    )),
})
MATH_OPERATIONS = frozenset(entry[0] for group in _MATH_BINDINGS.values() for entry in group.values())


def _math_library(link):
    if (link is None or link.kind not in (b"IUVI", b"PUPV") or link.path_encoding != b"PTH0"
            or link.path_type != 0 or link.path_components[:1] != (b"<vilib>",)
            or len(link.qualified_name) != 2 or link.qualified_name[-1] != link.path_components[-1]):
        return None
    return _MATH_BINDINGS.get((link.qualified_name[0], *link.path_components[1:-1]))


def is_math_link(link):
    group = _math_library(link)
    if group is None:
        return False
    name = link.path_components[-1]
    return any(key == name and (specialization is not None) == (link.kind == b"PUPV")
               for key, specialization in group)


def _math_binding(call, location):
    link, selected = call.dependency, call.specialization
    group = _math_library(link)
    require(group is not None and (selected is not None) == (link.kind == b"PUPV")
            and (selected is None or (selected.kind == b"IUVI" and _math_library(selected) is group)),
            "library_identity", "Unexpected NI Math library member or owner.", location)
    key = (link.path_components[-1], selected.path_components[-1] if selected else None)
    require(key in group, "call_specialization", "Unsupported NI Math specialization.", location)
    return (selected or link).path_components[-1], group[key]


def _ni_pde_object(saved):
    return (saved.family == "Refnum" and not saved.children and not saved.definition and
            saved.detail == (30, (b"NI_PDE.lvlib", b"NI_PDE.lvclass"),
                             (("field0", 0), ("field2", 0), ("multiItem", 1))))


def pde_panel_bindings(vi, graph):
    """Infer a specific problem type from the library operating on this wire only."""
    ports = {}
    if not any(node.kind in ("iUse", "polyIUse") for node in graph.nodes.values()):
        return ports
    links = read_dependencies(vi, b"LIbd")
    if not any(is_math_link(link) and link.qualified_name[0] == b"NI_PDE.lvlib" for link in links):
        return ports
    calls = read_call_links(vi, links)
    calls.update(read_call_links(vi, links, polymorphic=True))
    for call in calls.values():
        if not is_math_link(call.dependency) or call.dependency.qualified_name[0] != b"NI_PDE.lvlib":
            continue
        location = f"BDHb/uid:{call.uid}"
        _, (catalog, pattern, slots, schema) = _math_binding(call, location)
        require(catalog.startswith("math.pde.") and (call.pattern, call.slots) == (pattern, slots)
                and len(call.terminals) == len(schema), "library_connector", "Unverified PDE connector.", location)
        for port, row in zip(call.terminals, schema, strict=True):
            require((port.slot, port.output, port.flags) == row[:3], "library_connector", "PDE slot mismatch.", location)
            if row[-1] in ("pde_in", "pde_out"):
                require(_ni_pde_object(port.datatype), "library_connector", "Expected an NI PDE object.", location)
            elif row[-1] == "function":
                from import_labview_interfaces import specialized_pde_reference
                specialized_pde_reference(port.datatype, row[3], vi.textEncoding, location)
            elif row[-1] in ("type","position") and catalog.startswith("math.pde.define_boundary."):
                dim = b"1D" if catalog.split(".")[3].endswith("1d") else b"2D"
                member = b"PDE_BC Type.ctl" if row[-1]=="type" else b"PDE_BC Position " + dim + b".ctl"
                saved = port.datatype
                require(saved.family=="TypeDef" and saved.definition==(b"NI_PDE.lvlib", member)
                        and len(saved.children)==1 and saved.children[0].family=="NumInt32"
                        and saved.children[0].label==row[-1].encode("ascii"),
                        "library_connector","Unknown PDE boundary selector.", location)
                continue
            elif row[-1]=="type" and catalog.startswith("math.pde.define_initial."):
                member = b"PDE_IC Type.ctl"
                saved = port.datatype
                require(saved.family=="TypeDef" and saved.definition==(b"NI_PDE.lvlib", member)
                        and len(saved.children)==1 and saved.children[0].family=="NumInt32"
                        and saved.children[0].label==row[-1].encode("ascii"),
                        "library_connector","Unknown PDE initial condition selector.", location)
                continue
            elif row[-1] in ("x_scale", "y_scale") and catalog.startswith("math.pde.render."):
                saved = port.datatype
                require(saved.family=="TypeDef" and saved.definition==(b"LVOffsetAndMultiplierTypeDef.ctl",)
                        and len(saved.children)==1 and saved.children[0].family=="Cluster"
                        and saved.children[0].label==(b"X Scale" if row[-1]=="x_scale" else b"Y Scale"),
                        "library_connector","Unverified scale on NI PDE rendering.",location)
                continue
            elif catalog=="math.pde.render.helmholtz2d.polygon":
                saved = port.datatype
                if row[-1]=="plot_style":
                    require(saved.family=="TypeDef" and saved.definition==(b"NI_PDE.lvlib",b"PDE_Plot Style.ctl")
                            and len(saved.children)==1 and saved.children[0].family=="NumInt32",
                            "library_connector","Unverified 3D plot style.",location)
                if row[-1] not in ("triangulation_plot","pde_plot"):
                    continue
                require(saved.native_type(vi.textEncoding)==row[3],"library_connector","Unexpected polygon output.",location)
            elif row[-1]=="pde_plot" and catalog.startswith("math.pde.render."):
                pass
            elif not row[-1].startswith("axis_"):
                continue
            ports[port.terminal_uid] = row[3:]
    result = {}
    for wire in graph.signals.values():
        terminals = (wire.source, *wire.targets)
        definitions = {ports[u] for u in terminals if u in ports}
        if not definitions:
            continue
        require(len({t for t, _ in definitions}) == 1, "library_wiring",
                "The PDE wire carries incompatible problem types.", "BDHb")
        for u in terminals:
            term = graph.terminals.get(u)
            if not term or term.kind != "fPTerm":
                continue
            candidates = {(t, role) for t, role in definitions if (role not in ("pde_out","pde_plot","triangulation_plot")) == (u == wire.source)}
            require(len(candidates) == 1, "library_wiring", "Ambiguous PDE panel endpoint.", "BDHb")
            item = next(iter(candidates))
            require(result.setdefault(term.binding, item) == item, "library_wiring",
                    "Conflicting PDE terminal types.", "BDHb")
    return result


def special_float_controls(vi, graph):
    """Only allow each nonfinite default on its own verified NI ports."""
    if not any(node.kind == "iUse" for node in graph.nodes.values()):
        return {}
    try:
        links = read_dependencies(vi, b"LIbd")
        if not any(is_math_link(link) for link in links):
            return {}
        calls = read_call_links(vi, links)
    except ProfileRefusal:
        return {}
    limits = {"+Infinity": set(), "NaN": set()}
    for call in calls.values():
        if not is_math_link(call.dependency) or call.specialization is not None:
            continue
        name, (catalog, pattern, slots, schema) = _math_binding(call, f"BDHb/uid:{call.uid}")
        if catalog.startswith("math.fitting."):
            # Admit IEEE tokens only for an exact, wired NI record. Both the
            # slot and its field order must agree with the library contract.
            actual = tuple((t.slot, t.output, t.flags, t.datatype.native_type(vi.textEncoding)) for t in call.terminals)
            if (call.pattern, call.slots) == (pattern, slots) and actual == tuple(row[:4] for row in schema):
                for t, row in zip(call.terminals, schema, strict=True):
                    if not t.output and row[-1] in ("parameter_bounds", "initial_guess") and row[3].startswith("cluster<"):
                        limits.setdefault((row[-1], row[3]), set()).add(t.terminal_uid)
            continue
        if catalog in ("math.gamma.regularized_lower", "math.gamma.regularized_upper"):
            token, port = "+Infinity", "a"
        elif (catalog.startswith("math.statistics.probability.") and
              name in _DISTRIBUTIONS and _DISTRIBUTIONS[name][1] in ("triangular", "labview_triangular")):
            token, port = "NaN", "xmode"
        else:
            continue
        actual = tuple((t.slot, t.output, t.flags, t.datatype.native_type(vi.textEncoding)) for t in call.terminals)
        if (call.pattern, call.slots) == (pattern, slots) and actual == tuple(row[:4] for row in schema):
            limits[token].update(t.terminal_uid for t, row in zip(call.terminals, schema, strict=True)
                                 if not t.output and row[-1] == port and row[3] == "f64")
    return {graph.terminals[signal.source].binding: token for token, targets in limits.items()
            for signal in graph.signals.values()
            if signal.source in graph.terminals and graph.terminals[signal.source].kind == "fPTerm"
            and signal.targets and set(signal.targets) <= targets}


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
    def wired_type(p):
        if catalog.startswith("math.pde."):
            matched = next((t for i, _, _, t, role in schema if i == p.slot and role == "function"), None)
            if matched is not None:
                from import_labview_interfaces import specialized_pde_reference
                return specialized_pde_reference(p.datatype, matched, encoding, location).native_type(encoding)
        if catalog.startswith("math.pde.") and p.slot in (0, 4):
            require(_ni_pde_object(p.datatype), "library_connector", "Unverified PDE class or owner.", location)
            return next(t for i, _, _, t, _ in schema if i == p.slot)
        if catalog == "math.polynomial.plot" and p.output and p.slot == 3:
            graph = p.datatype
            # The XY terminal is positional. Some NI variants omit the X field label.
            require(graph.family == "Cluster" and not graph.definition
                    and [a.native_type(encoding) for a in graph.children] == ["array<f64>", "array<f64>"]
                    and [a.label for a in graph.children] in ([None, b"P(A)"], [b"Ramp Pattern", b"P(A)"]),
                    "library_connector", "Unverified X/Y output record of Polynomial Plot.", location)
            return 'cluster<"X":array<f64>,"Y":array<f64>>'
        return p.datatype.native_type(encoding)
    signature = tuple((p.slot, p.output, p.flags, wired_type(p)) for p in call.terminals)
    polymorphic = (((catalog in MATH_OPERATIONS or catalog in SGL_CALIBRATION_OPERATIONS
                     or catalog in ("numeric.data_manipulation.byte_array_checksum", "numeric.random_range"))
                    and call.dependency.kind == b"PUPV")
                   or catalog in (
                       "file.spreadsheet_read", "file.labview_spreadsheet_write",
                       "file.labview_xml_read", "file.labview_xml_write"))
    call_kind = "polyIUse" if polymorphic else "iUse"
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


@dataclass(frozen=True)
class SavedErrorRing:
    code: int
    message: str


def literal_error_ring(node, graph, dependencies, calls, types):
    """Recognize the expanded NI library call, including the saved error policy."""
    if (node.kind != "xNode" or node.flags != 640 or not node.bounds or len(node.regions) != 1
            or len(node.terminals) != 1 or node.frames or len(node.boundary_bindings) != 1):
        return None
    origins = [dep for dep in dependencies if dep.kind == b"XNXI" and node.uid in dep.diagram_offsets]
    if len(origins) != 1:
        return None
    dep = origins[0]
    if (dep.path_encoding, dep.path_type, dep.path_components, dep.qualified_name) != (
            b"PTH0", 0, (b"<vilib>", b"ErrorRing", b"Error Ring.xnode"), (b"Error Ring.xnode",)):
        return None
    region = graph.diagrams.get(node.regions[0])
    if not region or region.owner != node.uid or len(region.nodes) != 2 or len(region.signals) != 5:
        return None
    pair = {graph.nodes[k].kind: graph.nodes[k] for k in region.nodes}
    if pair.keys() != {"sRN", "iUse"} or any(
            x.diagram != region.uid or x.regions or x.frames or x.boundary_bindings for x in pair.values()):
        return None
    root, ctor = pair["sRN"], pair["iUse"]
    term = graph.terminals[node.terminals[0]]
    tunnel = graph.bindings.get(term.binding)
    if (not tunnel or tunnel.kind != "xTunnel" or tunnel.owner != node.uid or tunnel.flags != 513
            or (tunnel.uid,) != node.boundary_bindings or len(tunnel.terminals) != 2
            or term.uid not in tunnel.terminals or term.owner != node.uid or term.diagram != node.diagram
            or term.direction != "source" or types(tunnel) != _ERROR_CLUSTER
            or "id" not in tunnel.fields or tunnel.fields["id"].payload != b"error out"):
        return None
    mates = set(tunnel.terminals) - {term.uid}
    if len(mates) != 1:
        return None
    inner = graph.terminals[mates.pop()]
    if (inner.owner != root.uid or inner.diagram != region.uid or inner.binding != tunnel.uid
            or inner.direction != "sink" or inner.uid not in root.terminals):
        return None
    call = calls.get(ctor.uid)
    if (not call or call.uid != ctor.uid or call.specialization is not None or (call.pattern, call.slots) != (208, 10)
            or len(ctor.terminals) != call.slots):
        return None
    dep = call.dependency
    if (ctor.uid not in dep.diagram_offsets or
            (dep.kind, dep.path_encoding, dep.path_type, dep.path_components, dep.qualified_name) !=
            (b"IUVI", b"PTH0", 0, _ERROR_FROM_CODE_PATH, _ERROR_FROM_CODE_PATH[-1:])):
        return None
    if tuple((p.slot, p.output, p.flags, p.datatype.native_type(types.encoding))
             for p in call.terminals) != _ERROR_FROM_CODE_CONNECTOR:
        return None
    slots = {}
    for p in call.terminals:
        t = graph.terminals[p.terminal_uid]
        dc = graph.bindings.get(t.binding)
        if (t.owner != ctor.uid or t.diagram != region.uid or t.uid not in ctor.terminals or t.binding != p.binding_uid
                or not dc or dc.kind != "iUseDCO" or types(dc) != p.datatype.native_type(types.encoding)
                or "override" in dc.fields):
            return None
        slots[p.slot] = t.uid
    sources = {}
    for uid in region.signals:
        signal = graph.signals[uid]
        if (signal.diagram != region.uid or signal.source is None or len(signal.targets) != 1
                or len(signal.endpoints) != 2 or set(signal.endpoints) != {signal.source, *signal.targets}
                or graph.terminals[signal.source].direction != "source"
                or graph.terminals[signal.targets[0]].direction != "sink"):
            return None
        sources[signal.targets[0]] = signal.source
    if (sources.keys() != {inner.uid, slots[4], slots[5], slots[8], slots[9]} or sources[inner.uid] != slots[0]
            or len(root.terminals) != 5 or set(root.terminals) != {inner.uid, *(sources[slots[i]] for i in (4, 5, 8, 9))}):
        return None
    values = {}
    for i, datatype in ((4, "bool"), (5, "bool"), (8, "string"), (9, "i32")):
        t = graph.terminals[sources[slots[i]]]
        dc = graph.bindings.get(t.binding)
        if (t.owner != root.uid or t.diagram != region.uid or not dc or dc.kind != "bDConstDCO"
                or types(dc) != datatype or "override" in dc.fields or "ConstValue" not in dc.fields):
            return None
        raw = dc.fields["ConstValue"].payload
        try:
            values[i] = decode_constant_value(raw, datatype, f"BDHb/uid:{dc.uid}")
        except ProfileRefusal:
            return None
    # Warnings, suppressed call chains and NI's zero/multiplex codes have other contracts.
    if (values[4] is not False or values[5] is not True or values[9] in (0, 678100)
            or not isinstance(values[8], str) or not values[8] or "\0" in values[8]):
        return None
    return SavedErrorRing(values[9], values[8])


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
            elif is_math_link(call.dependency) and target not in bundle:
                name, binding = _math_binding(call, location)
                member, endpoints, defaults = _native_library_projection(
                    node, call, vi.textEncoding, wired, connected, producers, name, binding)
                if (call.dependency.path_components[1:-1] in ((b"gmath", b"1dexplo.llb"), (b"gmath", b"2dexplo.llb"), (b"gmath", b"zero.llb"))
                        and binding[0].startswith("math.formula.")):
                    member["labview_resource_error_call_chain"] = "NI_Gmath.lvlib:" + name.decode("ascii")
                if binding[0] in ("math.formula.substitute_variables", "math.formula.parse_table", "math.formula.eval_table", "math.formula.parse_node_table", "math.formula.eval_node_table"):
                    member["labview_resource_error_call_chain"] = "NI_Gmath.lvlib:" + name.decode("ascii")
                elif call.dependency.path_components[1:-1] == (b"gmath", b"parser.llb"):
                    # Select NI error semantics via the same persisted origin as Format Into String.
                    member["labview_resource_error_call_chain"] = ""
                if binding[0] in ("math.linear_algebra.eigenvalues_vectors",
                                   "math.linear_algebra.matrix_exp",
                                   "math.linear_algebra.matrix_log",
                                   "math.linear_algebra.generalized_eigenvalues_vectors",
                                   "math.linear_algebra.qz") or (
                        binding[0] == "math.linear_algebra.qr" and name == b"Complex QR Decomposition.vi") or (
                        binding[0] == "math.linear_algebra.svd" and name == b"Complex SVD Decomposition.vi") or (
                        binding[0] == "math.linear_algebra.schur" and name == b"Complex Schur Decomposition.vi") or (
                        binding[0] == "math.linear_algebra.generalized_svd" and
                        name in (b"Generalized SVD Decomposition.vi", b"Real Generalized SVD Decomposition.vi")):
                    member["labview_spectral"] = True
                elif binding[0].startswith("math.pde."):
                    member["labview_pde"] = True
                elif binding[0].startswith("math.geometry.") and name in _NI_GEOMETRY_VARIANTS:
                    member["geometry_variant"] = _NI_GEOMETRY_VARIANTS[name]
                elif binding[0].startswith("math.statistics.") and name in _NI_STATISTICS:
                    member["statistics_variant"] = "labview_" + _NI_STATISTICS[name]
                elif binding[0].startswith("math.statistics.probability."):
                    member["statistics_variant"] = _DISTRIBUTIONS[name][1]
                elif (binding[0] in ("math.optimization.qp.as", "math.optimization.qp.ip",
                                     "math.optimization.constrained", "math.optimization.global") or
                      binding[0].startswith("math.optimization.unconstrained.")):
                    member["labview_optimization"] = True
                elif binding[0].startswith("math.optimization.") and dependency.path_components[2] == b"opti.llb":
                    member["labview_optimization"] = True
                elif binding[0] in ("math.ode.euler", "math.ode.rk4", "math.ode.cash_karp54",
                                     "math.ode.linear_system_numeric",
                                     "math.ode.linear_system_symbolic",
                                     "math.ode.linear_nth_numeric",
                                     "math.ode.linear_nth_symbolic",
                                     "math.ode.solve", "math.ode.solve.reference",
                                     "math.dae.radau_iia5", "math.dae.radau_iia5.reference"):
                    member["labview_ode"] = True
                elif binding[0].startswith("math.fitting."):
                    variant = "confidence" if binding[0].endswith("_intervals") else "default"
                    member["fitting_variant"] = "labview_" + _FITTING_VARIANTS.get(name, variant)
                elif binding[0].startswith("math.calculus."):
                    variant = {b"2D Numeric Integration.vi": "2d", b"3D Numeric Integration.vi": "3d",
                               b"2D Quadrature (Formula).vi": "formula_2d",
                               b"3D Quadrature (Formula).vi": "formula_3d"}.get(name)
                    if not variant:
                        variant = {"math.calculus.numeric_integration": "1d",
                                   "math.calculus.quadrature": "formula_1d"}.get(binding[0], "default")
                    callback = {b"1D Quadrature (VI).vi": "function_1d", b"2D Quadrature (VI).vi": "function_2d",
                                b"3D Quadrature (VI).vi": "function_3d"}.get(name)
                    member["calculus_variant"] = "labview_" + (callback or variant)
                elif binding[0].startswith("math.interpolation."):
                    # The verified member fixes both grid and query rank. Persist
                    # that overload even when the input vectors are initially empty.
                    variant = {b"Create Mesh Grid (2D) (x array).vi": "x",
                               b"Interpolate 2D (1d xi,yi).vi": "query_axes",
                               b"Interpolate 2D (2d X,Y).vi": "grid_matrices",
                               b"Interpolate 2D Scattered (1D).vi": "points1d"}.get(name)
                    if variant:
                        member["interpolation_variant"] = variant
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
                member_name = call.dependency.path_components[-1]
                direct = _calibration_instance(call.dependency)
                family = _CALIBRATION_INSTANCES[member_name] if direct else member_name
                name = family[:-3] + b" (scaler).vi"
                binding = _SCALAR_CALIBRATION_BINDINGS[family]
                waveform = family[:-3] + b" (waveform).vi"
                instance = call.dependency if direct else call.specialization
                selected = instance.path_components[-1:] if instance else ()
                if selected == (waveform,):
                    name, binding = waveform, _waveform_calibration_binding(family, binding)
                elif family == b"Convert Thermocouple Reading.vi" and selected == (_THERMOCOUPLE_ARRAY,):
                    name, binding = _THERMOCOUPLE_ARRAY, _ARRAY_THERMOCOUPLE_BINDING
                if not direct:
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
            if ring := literal_error_ring(node, graph, dependencies, calls, types):
                result[node.uid] = (ring, {}, [], [])
                continue
            ports = invalid_message_xnode_ports(node, graph, calls, types)
            if ports is None:
                continue
            node_id = f"lv-node-{node.uid}"
            obj = {"id": node_id, "kind": "primitive", "type": "frog.studio.error.invalid_message",
                   "palette_catalog_id": "error.invalid_message", "label": "Invalid Message", "label_visible": True,
                   "documentation": {"summary": f"LabVIEW invalid-message xNode, source UID {node.uid}, saved diagram {node.regions[0]}."}}
            result[node.uid] = (obj, {uid: (node_id, port) for port, uid in ports.items()}, [], [])
    return result
