# SPDX-License-Identifier: Apache-2.0
"""Lower the saved DBL default comparison specializations of two NI Array VIs."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from import_labview_interfaces import match_call, read_call_links, read_connector, read_dependencies
from import_labview_panel import project_panel
from import_labview_profile import ProfileRefusal, require
from import_labview_source_diagram import decode_source_diagram


@dataclass(frozen=True)
class ComparisonProfile:
    operation: bytes
    family: bytes
    diagram_sha256: str
    primitive: tuple[int, int]
    catalog: str
    ports: tuple[tuple[int, str, str], ...]

    @property
    def class_name(self):
        return self.family + b" Functor"

    @property
    def class_identity(self):
        return "labview.comparison." + self.family.decode("ascii").lower() + "_functor"

    @property
    def class_filename(self):
        return self.family.decode("ascii") + "Functor.fclass"

    def has_class_link(self, links):
        filename = self.class_name + b".lvclass"
        expected = (b"<vilib>", b"Comparison", self.family, self.class_name, filename)
        owners = [link for link in links if link.kind == b"VIPI" and link.qualified_name[:1] == (filename,)]
        return len(owners) == 1 and (owners[0].qualified_name, owners[0].path_encoding, owners[0].path_type,
                                    owners[0].path_components) == ((filename, b"\x07\0"), b"PTH0", 0, expected)


_PROFILES = (
    ComparisonProfile(b"Sort 1D Array.vim", b"Less", "6111fb046e84ffd450c90b669a881dd65f72e62b0cc2744cac87563dceecd391",
                      (1120, 206), "array.sort_1d", ((11, "array", "array<f64>"), (3, "result", "array<f64>"))),
    ComparisonProfile(b"Search Unsorted 1D Array.vim", b"Equal",
                      "ecdf33b8e8714a129a4986d2521b0d89ded579427976dd53d9037f63358d0416",
                      (1901, 208), "array.search_1d", ((9, "start_index", "i32"), (10, "value", "f64"),
                                                      (11, "array", "array<f64>"), (2, "index", "i32"))),
)


def prepare_comparison_instances(vi):
    """Resolve only the class of an attested, saved default specialization."""
    from import_labview_bundle import is_embedded_instance_dependency

    if not hasattr(vi, "load_embedded_instance") or b"LIvi" not in vi.blocks:
        return {}, {}
    try:
        links = read_dependencies(vi, b"LIvi")
        profiles = [profile for profile in _PROFILES if profile.has_class_link(links)]
        if not profiles:
            return {}, {}
        calls = read_call_links(vi, occurrence_errors={})
    except ProfileRefusal:
        return {}, {}
    resolved, definitions = {}, {}
    for call in calls.values():
        if call.specialization is not None or not is_embedded_instance_dependency(call.dependency):
            continue
        try:
            instance = vi.load_embedded_instance(call.dependency.path_components[0])
            links = read_dependencies(instance, b"LIvi")
            digest = sha256(instance.blocks[b"BDHb"].getData(0).read()).hexdigest()
        except (ProfileRefusal, EOFError, KeyError, ValueError):
            continue
        for profile in profiles:
            generator = [link for link in links if link.kind == b"VIVI"]
            if (digest != profile.diagram_sha256 or not profile.has_class_link(links) or len(generator) != 1 or
                    (generator[0].path_components, generator[0].qualified_name, generator[0].path_encoding,
                     generator[0].path_type) != ((b"<vilib>", b"Array", profile.operation),
                                                (profile.operation,), b"PTH0", 0)):
                continue
            name = profile.class_name.decode("ascii")
            key = (name + ".lvclass").casefold()
            identities = dict(getattr(vi, "local_class_ids", {}))
            if key in identities and identities[key] != profile.class_identity:
                continue
            identities[key] = profile.class_identity
            vi.local_class_ids = identities
            instance.local_class_ids = {key: profile.class_identity}
            relative = Path("LabVIEW Library") / profile.class_filename
            definitions[relative] = {"format": "frog.class", "version": 1, "id": profile.class_identity,
                                     "revision": 1, "name": name, "parent": None, "fields": [], "methods": []}
            resolved[call.uid] = profile, instance
    return resolved, definitions


def project_comparison_call(profile, instance, source, node, call, wired, inputs, outputs):
    from import_labview_bundle import _ports, _static_call_node, member_presentation
    from import_labview_editable import layout, primitive_identity

    location = f"BDHb/uid:{node.uid}"
    connector = read_connector(instance)
    pairs = match_call(call, connector)
    expected = {slot: (name, dtype) for slot, name, dtype in profile.ports}
    expected[6] = ("", f'object<"{profile.class_identity}">')
    require(node.kind == "iUse" and (call.pattern, call.slots) == (120, 12) and
            {t.slot for t, _ in pairs} == expected.keys() and
            all(t.flags == b.connector_flags and t.datatype.native_type(instance.textEncoding) == expected[t.slot][1]
                for t, b in pairs), "comparison_connector", "The saved comparison connector differs from its verified instance.", location)
    require(set(node.terminals) & wired == {t.terminal_uid for t, _ in pairs} and
            all(t.terminal_uid in (outputs if t.output else inputs) for t, _ in pairs),
            "comparison_wiring", "The saved comparison call requires the original connector wires.", location)

    graph = decode_source_diagram(instance)
    containers = [n for n in graph.nodes.values() if n.diagram == graph.root and n.kind == "commentNode" and
                  len(n.regions) == 3 and all(n.fields.get(key) and n.fields[key].payload == b"\1"
                                              for key in ("activeDiag", "defaultDiag"))]
    require(len(containers) == 1, "comparison_specialization", "The installed comparison has no verified default region.", location)
    container, = containers
    active = container.regions[1]
    operations = [n for n in graph.nodes.values() if n.diagram == active and primitive_identity(n) == profile.primitive]
    require(len(operations) == 1, "comparison_specialization", "The default comparison operation changed.", location)
    operation, = operations
    panel, issues = project_panel(instance)
    title = profile.operation.decode("ascii")[:-4]
    presentation, _, binding_issues = member_presentation(instance, panel.values(), title)
    require(not issues and not binding_issues, "comparison_panel", "A saved comparison control has no verified value.", location)

    by_widget = {port.widget_uid: port.slot for port in connector.bindings}
    nodes, rails = [], {}
    for signal in graph.signals.values():
        if signal.diagram != graph.root:
            continue
        require(signal.source is not None and len(signal.targets) == 1, "comparison_wiring", "A default comparison rail is ambiguous.", location)
        ends = [graph.terminals[uid] for uid in (signal.source, *signal.targets)]
        boundary = [term for term in ends if term.owner == container.uid]
        bound = [term for term in ends if term.binding in by_widget]
        require(len(boundary) == len(bound) == 1, "comparison_wiring", "The saved comparison tunnel is not paired with a control.", location)
        terminal, = bound
        widget = panel[terminal.binding]
        node_id = f"lv-terminal-{terminal.uid}"
        nodes.append({"id": node_id, "kind": "widget_value", "widget": widget["id"],
                      "type": widget["valueType"], "label": widget["label"],
                      "layout": layout(terminal.bounds or graph.bindings[terminal.binding].bounds)})
        rails[boundary[0].binding] = (by_widget[terminal.binding], {"node": node_id, "port": "value"})

    operation_id = f"lv-node-{operation.uid}"
    edges, bound_slots = [], set()
    for signal in graph.signals.values():
        if signal.diagram != active or signal.source is None or len(signal.targets) != 1:
            continue
        start, end = [graph.terminals[uid] for uid in (signal.source, *signal.targets)]
        if start.owner == operation.uid:
            slot, destination = rails[end.binding]
            origin = {"node": operation_id, "port": expected[slot][0]}
        elif end.owner == operation.uid:
            slot, origin = rails[start.binding]
            destination = {"node": operation_id, "port": expected[slot][0]}
        else:
            continue
        bound_slots.add(slot)
        edges.append({"id": f"lv-wire-{signal.uid}", "from": origin, "to": destination})
    require(len(rails) == len(pairs) and bound_slots == expected.keys() - {6} and len(edges) == len(bound_slots),
            "comparison_wiring", "The default comparison operands differ from the saved concrete connector.", location)
    # Slot 6 participates in the saved compile-time type assertion. Keep it
    # and its real widget on the concrete SubFROG without adding a runtime test.
    nodes.append({"id": operation_id, "kind": "primitive", "type": "frog.studio." + profile.catalog,
                  "palette_catalog_id": profile.catalog, "label": title, "layout": layout(operation.bounds)})
    relative = Path("LabVIEW Library") / Path(call.dependency.path_components[0].decode("ascii")).with_suffix(".frog")
    summary = (f"Source LabVIEW: {source.name}, VINS/{relative.with_suffix('.vi').name}. "
               f"<vilib>/Array/{profile.operation.decode('ascii')}, default specialization, saved region {active}.")
    document = {"format": "frog.document.draft", "draft_revision": 10, "language": "FROG", "title": title,
                "metadata": {"name": title, "description": summary},
                "classes": [{"id": profile.class_identity, "revision": 1, "path": profile.class_filename}],
                "frontPanel": {"widgets": list(panel.values())}, "diagram": {"nodes": nodes, "edges": edges},
                **presentation}
    in_ports, out_ports = _ports(panel.values())
    call_node = _static_call_node(node, relative, title, presentation["icon"]["svg"], in_ports, out_ports)
    return relative, document, call_node, {t.terminal_uid: (call_node["id"], f"slot-{t.slot}") for t, _ in pairs}
