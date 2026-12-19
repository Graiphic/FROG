# SPDX-License-Identifier: Apache-2.0
"""Checked LabVIEW 20 event and queue dataflow. No dispatch by document identity."""
from collections import Counter

from import_labview_panel import resource_payload
from import_labview_structured import SCALAR_PORTS
from import_labview_profile import require


def native(uid, op, **config):
    return {"id": uid, "kind": "primitive", "type": "frog.studio." + op,
            "palette_catalog_id": op, "label_visible": False, **config}


def typed_operation(node, graph, types, wired, targets, panel):
    from import_labview_editable import primitive_identity
    ts = [graph.terminals[t] for t in node.terminals]
    if not ts or any(t.binding not in graph.bindings or t.owner != node.uid for t in ts):
        return None
    bs = [graph.bindings[t.binding] for t in ts]
    dt = tuple(types(b) for b in bs)
    flags = tuple(b.flags or 0 for b in bs)
    uid = f"lv-node-{node.uid}"

    def bind(op, names, outs, **config):
        if len(names) != len(ts) or any(t.uid in wired and
                (not names[i] or t.direction != ("source" if i in outs else "sink")) for i, t in enumerate(ts)):
            return None
        return native(uid, op, **config), {t.uid: (uid, name) for t, name in zip(ts, names) if name}

    if node.kind == "prim":
        key = primitive_identity(node)
        signatures = {
            (1058, 35): [("i32", "i32")],
            (1062, 96): [("bool", "bool", "bool")],
            (1102, 109): [("bool", k, k) for k in ("i32", "u32")],
            (1103, 110): [("bool", "f64", "i32")],
            (1142, 56): [("i32", "f64")],
            (1147, 63): [("f64", "i32")],
            (1302, 165): [("u32", "u32")],
            (1809, 139): [("array<i32>", "array<u32,rank=2>")],
        }
        expected_flags = {1062: 65536, 1102: 65536, 1103: 65536, 1302: 640}
        if dt not in signatures.get(key, ()) or node.flags != expected_flags.get(key[0]):
            return None
        if any((b.fields["parmIndex"].value if "parmIndex" in b.fields else 0) != i
               or (b.kind != "parm" and not (key == (1058, 35) and not i and b.kind == "overridableParm"
                   and b.fields.get("override") and b.fields["override"].value == 3))
               for i, b in enumerate(bs)):
            return None
        if key == (1058, 35):
            return bind("numeric.decrement", ("result", "in"), {0})
        op, outputs, inputs = SCALAR_PORTS[key]
        return bind(op, outputs + inputs, {0})
    if node.kind == "ctlRefConst" and len(ts) == 1 and bs[0].kind == "ctlRefDCO":
        target = targets.get(node.uid)
        widget = panel.get(target["widget_uid"]) if target else None
        schema = types.schema(bs[0])
        if not widget or not schema or len(schema.children) != 1 or not schema.reference_class():
            return None
        value = schema.children[0]
        if value.native_type(types.encoding) != widget["valueType"] or target["value_type"] != widget["valueType"]:
            return None
        return bind("application_control.reference", ("reference_out",), {0}, studio_application_control={
            "profile": "frog.studio.application_control@1", "kind": "reference",
            "expected_class": schema.reference_class(), "method_id": "", "properties": [], "parameters": [],
            "target": {"kind": "widget", "owner_document": "", "widget_id": widget["id"]},
            "value_schema": resource_payload(value, types.encoding)})
    if node.kind == "propNode" and node.flags in (640, 2097792) and len(ts) == 5 and flags[:4] == (65536, 262145, 131072, 524289):
        schema = types.schema(bs[0])
        prop = bs[4].fields.get("propList")
        error = 'cluster<"status":bool,"code":i32,"source":string>'
        if (not schema or len(schema.children) != 1 or not schema.reference_class() or not prop
                or len(prop.children) != 1 or flags[-1] not in (0, 1)
                or dt != (dt[0], dt[0], error, error, schema.children[0].native_type(types.encoding))
                or ts[0].uid not in wired or ts[-1].uid not in wired):
            return None
        row = {f.tag: f for f in prop.children[0].children}
        if not {"PropItemName", "PropItemCode"} <= row.keys():
            return None
        member = {(b"Value", 104013842): "value", (b"Val(Sgnl)", 104013860): "value_signaling"}.get(
            (row["PropItemName"].payload, row["PropItemCode"].value))
        if not member or (member == "value_signaling" and flags[-1]):
            return None
        return bind("application_control.property_node",
                    ("reference_in", "reference_out", "error_in", "error_out", "property:" + member),
                    {1, 3, 4} if flags[-1] else {1, 3}, studio_application_control={
            "profile": "frog.studio.application_control@1", "kind": "property", "method_id": "", "parameters": [],
            "expected_class": schema.reference_class(), "target": {"kind": "unbound", "owner_document": "", "widget_id": ""},
            "properties": [{"id": member, "member_id": member, "mode": "read" if flags[-1] else "write"}],
            "value_schema": resource_payload(schema.children[0], types.encoding)})
    if node.kind == "aIndx" and node.flags in (None, 0x80000):
        if flags == (0x20000, 1, 0x600000) and dt == (f"array<{dt[1]}>", dt[1], "i32"):
            return bind("array.index", ("array", "element", "index"), {1}, index_default_if_out_of_bounds=True)
        if flags == (0x20000, 1, 0x200000, 0x400000) and dt == (f"array<{dt[1]},rank=2>", dt[1], "i32", "i32"):
            return bind("array.index", ("array", "element", "index", "index:0:1"), {1}, index_default_if_out_of_bounds=True)
        if (flags == (0x20000, 1, 0x280000, 0x410000) and dt[0] == "array<i32,rank=2>"
                and bs[1].type_kind == "SubArray" and not wired.intersection(node.terminals[2:])):
            return bind("array.index", ("array", "element", None, None), {1}, index_default_if_out_of_bounds=True)
        if (flags == (0x20000, 1, 0x680000, 0x40001, 0x680000) and bs[0].type_kind == "SubArray"
                and dt[1:] == ("i32",) * 4):
            return bind("array.index", ("array", "element", None, "element:1", None), {1, 3},
                        index_array_outputs=2, index_default_if_out_of_bounds=True)
    if node.kind == "aReplace" and flags == (0x20000, 1, 0x40000, 0x200000, 0x400000):
        if dt == ("array<u32,rank=2>",) * 2 + ("u32", "i32", "i32"):
            return bind("array.replace_subset", ("array", "result", "subset", "index", "index:0:1"), {1})
    if node.kind == "aInit" and flags == (0x20000, 1, 0, 0) and dt == ("u32", "array<u32,rank=2>", "i32", "i32"):
        return bind("array.initialize", ("element", "result", "size", "input_3"), {1}, array_function_terminals=2)
    if node.kind == "aBuild" and node.flags == 65536 and flags == (1, 0, 0x50000):
        if dt == (f"array<{dt[1]}>", dt[1], f"array<{dt[1]}>"):
            return bind("array.build", ("result", "array_a", "array_b"), {0},
                        build_array_inputs=2, build_array_concatenate=True)
    if node.kind == "aDelete" and node.flags == 0x40000 and flags == (0x40001, 0x20000, 0x40000, 1, 0x600000):
        if dt == (dt[0], f"array<{dt[0]}>", "i32", f"array<{dt[0]}>", "i32") and ts[2].uid not in wired:
            return bind("array.delete", ("deleted", "array", None, "result", "index"), {0, 3})
    if (node.kind == "cpdArith" and node.flags == 0xb0000 and dt == ("bool",) * 4
            and flags == (0x20001, 0x40000, 0x40000, 0x40000)):
        return bind("boolean.or", ("result", "a", "b", "input_3"), {0})
    return None


def link(d, src, dst, name):
    d["edges"].append({"id": name, "from": {"node": src[0], "port": src[1]},
                       "to": {"node": dst[0], "port": dst[1]}})


def array_record_literal(ident, field, stream, types):
    """Use the editable array widget cell codec for flat integer records."""
    import json
    from import_labview_editable import bounds
    if len(field.detail) != 1 or len(field.children) != 1 or field.children[0].family != "Cluster":
        return None
    record = field.children[0]
    ids = record.cluster_ids(types.encoding)
    count = int.from_bytes(stream.read(4), "big")
    if (not ids or not 1 <= count <= 256 or len(ids) > 16 or
            not all(item.native_type(types.encoding) == "i32" for item in record.children)):
        return None
    dtype = record.native_type(types.encoding)
    members = []
    for i, key in enumerate(ids):
        label = (record.children[i].field_label() or key.encode(types.encoding)).decode(types.encoding)
        widget = {"id": f"member-{i}", "classId":"frog.widgets.numeric_control", "role":"control",
                  "valueType":"i32","label":label,"bounds":bounds(8, 24 + i*50, 94, 24),
                  "props":{"data_type.representation":"i32", "label.visible":True}, "state":{"value":0}}
        members.append({"field_id":key,"technical_name":label,"logical_order":i,"widget":widget})
    height = 10 + 50 * len(ids)
    template = {"id":ident + "-cell", "classId":"frog.widgets.cluster_control", "role":"control",
                "valueType":dtype,"label":"","bounds":bounds(0,0,110,height),
                "props":{"cluster.auto_sizing":"none","cluster.elements":members,"label.visible":False}}
    values = []
    for i in range(count):
        fields = []
        for member in members:
            number = int.from_bytes(stream.read(4), "big", signed=True)
            widget = dict(member["widget"], state={"value":number})
            fields.append({"field_id":member["field_id"], "value":{"array_cell_value":1, "valueType":"i32",
                           "value":widget,"initial_value":str(number),"numeric_value_present":True}})
        values.append(json.dumps({"array_cell_value":1,"valueType":dtype,"value":{"fields":fields}},ensure_ascii=False))
    return native(ident, "numeric.numeric_array_constant", value_type=dtype, text=values[0],
                  array_element_template=json.dumps(template,ensure_ascii=False),
                  array_constant={"rank":1,"shape":[count],"first_indices":[0],"visible_counts":[1],
                                  "one_dimensional_vertical":True, "cell_size":{"width":110,"height":height},
                                  "values":values})


def complete(document, mapping, graph, types):
    from import_labview_editable import walk_nodes
    ns = {n["id"]:n for n in walk_nodes(document["diagram"])}
    diagrams = {graph.root:document["diagram"]}
    for node in graph.nodes.values():
        obj = ns.get(f"lv-node-{node.uid}")
        if not obj or not node.regions:
            continue
        for region, entry in zip(node.regions, obj["regions"], strict=True):
            diagrams[region] = entry["diagram"]
    for t in graph.terminals.values():
        name = f"lv-terminal-{t.uid}"
        obj = ns.get(name)
        if not obj or not obj["type"].endswith(".untranslated"):
            continue
        binding = graph.bindings[t.binding]
        require(binding.kind == "bDConstDCO" and "ConstValue" in binding.fields,
                "constant", "Expected a stored constant.", f"BDHb/uid:{t.uid}")
        from import_labview_panel import unbound_reference
        schema = types.schema(binding)
        require(schema and schema.reference_class() == "frog.sync.queue" and binding.fields["ConstValue"].payload in (bytes(4),bytes(5)),
                "literal", "Expected an empty typed reference.", f"BDHb/uid:{t.uid}")
        layout = obj["layout"]
        obj.clear()
        obj.update(native(name,"application_control.reference",layout=layout,
                          studio_application_control=unbound_reference(schema, types.encoding)))
        for e in diagrams[t.diagram]["edges"]:
            if e["from"]["node"] == name:
                e["from"]["port"] = "reference_out"
        mapping["endpoints"][t.uid]["port"] = "reference_out"
    for node in graph.nodes.values():
        name = f"lv-node-{node.uid}"
        obj = ns.get(name)
        if not obj:
            continue
        d = diagrams[node.diagram]
        if node.kind == "eventStruct":
            entries = node.fields["EventNodeEvents"].children
            seen = set()
            for entry in entries:
                f = {x.tag: x.value for x in entry.children}
                index = f["diagramIdx"]
                require(0 <= index < len(node.regions) and index not in seen and not f["dynIndex"] and not f["eSource"],
                        "event_source", "Expected one static subscription per arm.", f"BDHb/uid:{node.uid}")
                seen.add(index)
                r = obj["regions"][index]
                if r["event"]["kind"] == "value_change":
                    require((f["source"], f["type"], f["eFlags"], f["regFlags"]) == (3, 1073741826, 4, 1)
                            and f["ddoUID"] and r["event"].get("source"), "event_source",
                            "Expected a statically bound Value Change.", f"BDHb/uid:{node.uid}")
                    continue
                rid = node.regions[f["diagramIdx"]]
                sub = r["diagram"]
                key = (f["source"], f["type"], f["eFlags"], f["ddoUID"])
                require(key in ((4, 1073741825, 1, 0), (5, 1073741847, 2, 0)),
                        "event_source", "Unknown event subscription.", f"BDHb/uid:{node.uid}")
                timeout = f["source"] == 4
                require(f["regFlags"] == (0 if timeout else -2147483647), "event_registration",
                        "Unexpected event registration flags.", f"BDHb/uid:{node.uid}")
                event = {"kind": "timeout"} if timeout else {"kind": "user",
                    "studio_bindings":[{"kind":"key_down", "source":"this_vi", "source_scope":"vi"}]}
                title = "Timeout" if timeout else "Key Down"
                r.update(event=event, event_label=title, subdiagram_label_text=title,
                         studio_event_data_node_visible=not timeout)
                if not timeout:
                    r.update(event_data_fields=["virtual_key"],studio_event_vkey_encoding="enum-v1")
                for shelf in graph.nodes.values():
                    if shelf.kind != "eventDataNode" or shelf.diagram != rid:
                        continue
                    ident = f"lv-node-{shelf.uid}"
                    for edge in sub["edges"]:
                        if edge["from"]["node"] != ident:
                            continue
                        t = int(edge["from"]["port"].removeprefix("lv-port-"))
                        bt = graph.bindings[graph.terminals[t].binding]
                        require(not timeout and bt.fields["i"].value == 6 and
                                types(bt) == 'enum<"labview.enum.b13c9937a9312f0f7a1f9573",u16>',
                                "event_field", "Expected the VKey field.", f"BDHb/uid:{t}")
                        edge["from"].update(node=name, port="event_data.virtual_key")
                        mapping["endpoints"][t].update(node=name, port="event_data.virtual_key")
                    for tid in shelf.terminals:
                        if mapping["endpoints"].get(tid, {}).get("node") == ident:
                            del mapping["endpoints"][tid]
                    sub["nodes"].remove(ns[ident])
            require(len(seen) == len(node.regions), "event_source", "Missing event arm.", f"BDHb/uid:{node.uid}")
        if node.kind == "select":
            complete_cases(node, obj, graph.selections[node.uid], types.encoding)
        if node.kind in ("select","eventStruct","forLoop","whileLoop"):
            for t in obj["boundary"]["outputs"] + obj["structure_tunnels"]:
                binding = graph.bindings[int(t["id"].removeprefix("lv-tunnel-"))]
                if binding.kind == "selTun" and binding.flags == 0x300801:
                    t["use_default_if_unwired"] = True
                if binding.kind == "lpTun" and node.kind == "forLoop" and (binding.flags or 0) & 1:
                    t["tunnel_mode"] = "indexing"
            if node.kind == "whileLoop" and any(graph.bindings[i].kind=="lTst" and graph.bindings[i].flags == 1
                                                for i in node.boundary_bindings):
                obj["structure_terminals"]["condition"]["role"] = "continue_while_true"
            if node.kind == "whileLoop":
                # The editor restores its authoring switch independently of the FIR terminal.
                obj["while_loop_stop_if_true"] = obj["structure_terminals"]["condition"]["role"] == "stop_if_true"
        if node.kind == "cpdArith" and node.flags == 0xb0000:
            extra = native(name+"-first","boolean.or")
            extra["layout"] = dict(obj["layout"],x=obj["layout"]["x"]-110)
            d["nodes"].append(extra)
            terminals = {mapping["endpoints"][tid]["port"]: tid for tid in node.terminals}
            for edge in d["edges"]:
                if edge["to"]["node"] == name:
                    original = edge["to"]["port"]
                    if original == "input_3":
                        edge["to"]["port"] = "b"
                    else:
                        edge["to"]["node"] = extra["id"]
                    mapping["endpoints"][terminals[original]].update(edge["to"])
            link(d,(extra["id"],"result"),(name,"a"),name+"-combine")
    # Resolve each strict control through its saved DDO. The native reference
    # class must be concrete at the Bundle boundary, including the initial value.
    classes = {}
    widgets = {w["id"]: w for w in document["frontPanel"]["widgets"]}
    for n in ns.values():
        app = n.get("studio_application_control")
        if app and app["target"]["kind"] == "widget":
            cls = widgets[app["target"]["widget_id"]]["classId"]
            require(classes.setdefault(app["expected_class"], cls) == cls, "ref_class",
                    "Strict controls have differing concrete classes.", "FPHb")
    for n in ns.values():
        app = n.get("studio_application_control")
        if app:
            app["expected_class"] = classes.get(app["expected_class"], app["expected_class"])
    for edge in (e for d in diagrams.values() for e in d["edges"]):
        if edge["to"]["port"] == "timeout" and ns[edge["to"]["node"]].get("structure_type") == "event_structure":
            clock = ns[edge["from"]["node"]]
            require(clock["type"] == "frog.studio.numeric.numeric_constant" and clock["value_type"] == "i32",
                    "event_timeout", "Expected a constant timeout.", "BDHb")
            require(sum(e["from"]["node"] == clock["id"] for d in diagrams.values() for e in d["edges"]) == 1,
                    "event_timeout", "Cannot widen a shared timeout.", "BDHb")
            clock["value_type"] = "i64"
    fit_color_array(widgets, ns, diagrams.values())
    adapt_keys(document["diagram"], classes)
    return document


def adapt_keys(d, classes):
    old = "labview.enum.b13c9937a9312f0f7a1f9573"
    new = "frog.event.virtual_key.v1"
    def key_type(s):
        for cls, actual in classes.items():
            s = s.replace(f'ref<"{cls}",', f'ref<"{actual}",')
        return s.replace(f'enum<"{old}",u16>', f'enum<"{new}",u32>')
    for n in d["nodes"]:
        if n.get("type") in ("frog.studio.boolean.or", "frog.studio.boolean.not"):
            n["type"] = "frog.core." + n["type"].split(".")[-1]
        ec = n.get("enum_constant", {})
        if ec.get("domain_id") == old:
            ec["domain_id"] = new
            n["value_type"] = "u32"
            for item in ec["items"]:
                item["id"] = item["label"]
        if "regions" not in n:
            continue
        for t in n.get("structure_tunnels", []):
            t["value_type"] = key_type(t["value_type"])
        for t in n["boundary"]["inputs"] + n["boundary"]["outputs"]:
            t["type"] = key_type(t["type"])
        sel = n.get("structure_terminals", {}).get("selector", {})
        if old in sel.get("type", ""):
            sel["type"] = key_type(sel["type"])
            choices = {t["item_id"]:t["display_name"] for t in sel["enum_items"]}
            for t in sel["enum_items"]:
                t["item_id"] = choices[t["item_id"]]
            for r in n["regions"]:
                for m in r.get("matches", []):
                    m["item"] = choices[m["item"]]
        for r in n["regions"]:
            adapt_keys(r["diagram"], classes)


def complete_cases(node, obj, selection, encoding):
    """LV20 stores exact string indices and inclusive enum ranges separately."""
    loc = f"BDHb/uid:{node.uid}"
    selector = obj["structure_terminals"]["selector"]
    regions = obj["regions"]
    if selector["type"] == "bool":
        require(len(regions) == 2 and {m["value"] for r in regions for m in r.get("matches", [])
                if m["kind"] == "boolean_exact"} == {True, False} and all("draft_text" not in r for r in regions),
                "case_boolean", "Expected both Boolean cases.", loc)
        return
    require(node.fields["SelectSelLabFlags"].payload == b"\x10\xdc" and selection.default_index is None,
            "case_mode", "Expected exact cases and implicit first default.", loc)
    matches = {region: [] for region in node.regions}
    seen = set()
    for rule in selection.range_rules:
        require(rule.region in matches, "case_region", "Unknown target case.", loc)
        if selector["type"] == "string":
            table = node.fields.get("SelectStringArray")
            require(table and rule.start_kind == rule.end_kind == 0 and
                    0 <= rule.start == rule.end < len(table.children), "case_range",
                    "Expected one exact string per entry.", loc)
            value = table.children[rule.start].payload.decode(encoding)
            require(value not in seen, "case_range", "Duplicate string case.", loc)
            seen.add(value)
            matches[rule.region].append({"kind": "string_exact", "value": value})
        else:
            require(selector["type"] == 'enum<"labview.enum.b13c9937a9312f0f7a1f9573",u16>' and
                    0 <= rule.start <= rule.end < len(selector["enum_items"]) and
                    ((rule.start_kind == rule.end_kind == 0 and rule.start == rule.end) or
                     rule.start_kind == rule.end_kind == 1), "case_range", "Unsupported virtual key range.", loc)
            for k in range(rule.start, rule.end + 1):
                require(k not in seen, "case_range", "Overlapping virtual key cases.", loc)
                seen.add(k)
                matches[rule.region].append({"kind": "enum_item", "item": f"lv-ordinal-{k}"})
    for i, (rid, r) in enumerate(zip(node.regions, regions, strict=True)):
        require((i == 0 or (matches[rid] and not r.get("default"))) and
                (not r.get("matches") or r["matches"] == matches[rid]), "case_region",
                "Case label and saved range disagree.", loc)
        r["matches"] = matches[rid]
        r.pop("draft_text", None)
    regions[0]["default"] = True


def fit_color_array(widgets, ns, diagrams):
    """Use spare pixels in an existing frame when an initialized row/column would be hidden."""
    for diagram in diagrams:
        sources = {(e["to"]["node"], e["to"]["port"]): e["from"]["node"] for e in diagram["edges"]}
        for (target, port), source in sources.items():
            if port != "property:value" or ns[source].get("palette_catalog_id") != "array.initialize":
                continue
            ref = ns.get(sources.get((target, "reference_in")), {})
            wid = ref.get("studio_application_control", {}).get("target", {}).get("widget_id")
            if wid not in widgets:
                continue
            widget = widgets[wid]
            props = widget["props"]
            if not props.get("element.template", {}).get("props", {}).get("display.color_box"):
                continue
            sizes = [ns.get(sources.get((source, p)), {}) for p in ("size", "input_3")]
            if not all(n.get("value_type") == "i32" and n.get("text", "").isdigit() for n in sizes):
                continue
            counts = props["viewport.visible_counts"]
            for i, dimension in enumerate(("height", "width")):
                size = int(sizes[i]["text"])
                if counts[i] < size <= 256 and size * props["element.cell_" + dimension] + 8 <= widget["bounds"][dimension]:
                    counts[i] = size

def qualify(document, mapping, graph, types):
    """Prove the static producer/consumer profile before promoting an editable projection."""
    from import_labview_editable import primitive_identity, walk_nodes
    from import_labview_profile import ProfileRefusal

    def check(test, uid=None):
        require(test, "queue_event_profile", "Unverified queued event dataflow or source binding.",
                f"BDHb/uid:{uid}" if uid is not None else "BDHb")

    check(not any(mapping.get(k) for k in ("detached_regions", "skipped_members", "unreadable_members",
                                           "dependencies", "class_diagnostics")))
    counts = Counter(n.kind for n in graph.nodes.values())
    check(counts["eventStruct"] == counts["mergeErrors"] == 1 and counts["eventDataNode"] == 3)
    primitives = Counter(primitive_identity(n) for n in graph.nodes.values() if n.kind == "prim")
    check(Counter(primitive_identity(n) for n in graph.nodes.values() if n.diagram == graph.root and n.kind == "prim")
          == Counter(((9108, 479), (9109, 480), (9111, 482))))
    check(primitives[(9108, 479)] == primitives[(9109, 480)] == primitives[(9113, 485)] == 1
          and primitives[(9111, 482)] > 0)
    check(counts.keys() <= {"sRN", "nMux", "prim", "ctlRefConst", "propNode", "aIndx", "aBuild", "aDelete",
                           "aReplace", "aInit", "cpdArith", "eventDataNode", "eventStruct", "mergeErrors",
                           "whileLoop", "select", "forLoop"})
    wires = {tid for signal in graph.signals.values() for tid in signal.endpoints}
    for issue in mapping["reader_issues"]:
        signal = graph.signals.get(issue.get("uid"))
        check(issue["code"] == "signal_state_unqualified" and signal and signal.state == 17 and
              len(signal.targets) == 2 and all(types(graph.bindings[graph.terminals[tid].binding]) == "i32"
                                               for tid in signal.endpoints), issue.get("uid"))
        producer = graph.nodes[graph.terminals[signal.source].owner]
        consumers = [graph.nodes[graph.terminals[tid].owner] for tid in signal.targets]
        check(producer.kind == "prim" and primitive_identity(producer) == (1057, 34)
              and any(n.kind == "nMux" for n in consumers)
              and any(n.kind == "prim" and primitive_identity(n) == (1103, 110) for n in consumers), signal.uid)
    for note in mapping["notes"]:
        code = note["code"]
        uid = note.get("node_uid")
        node = graph.nodes.get(uid)
        b = graph.bindings.get(note.get("binding_uid"))
        if code == "register_lifetime_unqualified":
            check(node.kind == "whileLoop" and b.uid in node.boundary_bindings, uid)
            if b.kind == "lSR":
                other = graph.bindings[b.fields["rsrDCO"].uid]
                check(other.uid in node.boundary_bindings and other.kind == "rSR" and types(b) == types(other), uid)
                pair = other.fields["lsrDCOList"].children
                check(len(pair) == 1 and pair[0].uid == b.uid, uid)
                faces = [t for t in graph.terminals.values() if t.binding in (b.uid, other.uid)]
                check(len(faces) == 4 and all(t.uid in wires for t in faces if t.diagram != node.diagram), uid)
                check(all((t.uid in wires) == (other.flags == 1) for t in faces if t.diagram == node.diagram), uid)
            else:
                check(b.kind == "rSR" and b.flags in (1, 2424833), uid)
        elif code == "unwired_boundary_role":
            check((b.kind, b.flags) in (("lSR", None), ("selTun", 0x300801)), uid)
        elif code == "native_boundary_type_differs":
            check(node.kind == "eventStruct" and node.fields["timeOutDCO"].uid == b.uid
                  and (note["source_type"], note["native_type"]) == ("i32", "i64"), uid)
        elif code == "loop_condition_polarity_unqualified":
            check(node.kind == "whileLoop" and b.kind == "lTst" and b.flags in (1, 65537), uid)
        elif code == "loop_tunnel_mode_unqualified":
            check(b.kind == "lpTun" and ((node.kind == "forLoop" and b.flags in (0x801, 0x1000801)
                  and types(b).startswith("array<")) or (node.kind == "whileLoop" and b.flags == 0x40800
                  and types(b).startswith('ref<"frog.sync.queue",'))), uid)
        elif code in ("case_rule_unqualified", "case_match_unqualified", "case_default_unqualified"):
            check(node.kind == "select" and uid in graph.selections, uid)
        elif code == "event_binding_unqualified":
            check(node.kind == "eventStruct", uid)
        elif code == "untranslated_operation":
            check(node.kind == "eventDataNode", uid)
        elif code == "terminal_reference":
            check(note.get("object") == "queue", uid)
        else:
            raise ProfileRefusal(code, note["message"], note.get("resource", "BDHb"))
    complete(document, mapping, graph, types)
    nodes = {n["id"]: n for n in walk_nodes(document["diagram"])}
    check(not any(n["type"].endswith(".untranslated") for n in nodes.values()))
    check(wires <= mapping["endpoints"].keys())
    check(not any("lv-port-" in mapping["endpoints"][tid]["port"] for tid in wires))
    check(all(mapping["endpoints"][tid]["node"] in nodes for tid in wires))
    edges = {e["id"] for e in document["diagram"]["edges"]}
    for n in nodes.values():
        for r in n.get("regions", ()):
            check("draft_text" not in r)
            edges.update(e["id"] for e in r["diagram"]["edges"])
    check(graph.signals.keys() == mapping["signals"].keys())
    for uid, s in graph.signals.items():
        routed = mapping["signals"][uid]["edges"]
        check(s.source and s.targets and len(routed) == len(s.targets) and set(routed) <= edges, uid)
    mapping["resolved_projection_notes"] = mapping["notes"]
    mapping["checked_signal_states"] = mapping["reader_issues"]
    mapping.update(notes=[], reader_issues=[], execution_profile="labview-queued-panel-events-v1")
