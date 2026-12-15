<p align="center">
  <img src="../FROG logo.svg" alt="FROG logo" width="140" />
</p>

<h1 align="center">FROG Version Matrix</h1>

<p><strong>Integration clarification — 2 October 2026:</strong>
the <a href="../Expression/Frog%20source%20guide.md">source guide</a> uses the
existing public v0.1 syntax. The
<a href="../docs/studio-source-compatibility.md">Studio/source record</a>
does not introduce a source version or claim universal implementation support.
Typed Binding v1 requires a consistent resolved Enum definition, including names,
values and order; see its <a href="../docs/enum-definition-conformance-matrix.md">qualification cases</a>.
Consumer qualification and explicit draft migration remain separate gates.</p>

<p align="center">
  <strong>Centralized current-status table for the published FROG specification corpus</strong><br/>
  <em>FROG — Free Open Graphical Language</em>
</p>

<hr/>

<h2>Purpose</h2>

<p>
This matrix summarizes the current repository-visible status of major FROG specification and reference surfaces.
It does not define document-specific versions.
Version governance remains centralized in this directory and in the repository history.
</p>

<p>
As checked on 2026-09-06, the repository contains 47 numbered example directories, <code>01</code> through <code>47</code>. The public reference runtime closure remains bounded to Examples <code>01</code> through <code>15</code>.
Runtime development for later examples continues in Graiphic's proprietary <code>Graiphic/FROG-Runtime</code> repository unless a later public reference surface is explicitly promoted.
Graiphic production runtime and IDE development may continue in proprietary repositories without redefining the public specification.
</p>

<p>
The detailed tables below retain historical, partial snapshots of the early corridor and widget families.
They are not an exhaustive capability registry for all 47 dossiers, and a historical “Published and tested” cell is not a fresh execution result.
Current support claims require the corresponding dossier, declared reference-runner stage and dated validation evidence.
Read <a href="../Expression/Source%20compatibility%20and%20profiles.md">Source compatibility and implementation profiles</a> for the separate Read, Preserve, Edit, Validate, Lower and Execute boundaries.
</p>

<hr/>

<h2>Historical Partial Executable Example Closure Matrix (01–07)</h2>

<table>
  <thead>
    <tr>
      <th>Example</th>
      <th>Source</th>
      <th>FIR</th>
      <th>Lowering</th>
      <th>Contract</th>
      <th>Runtime acceptance</th>
      <th>LLVM proof</th>
      <th>Current note</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>01 Pure Addition</td><td>Published</td><td>Published</td><td>Published</td><td>Common surface</td><td>Published</td><td>Published</td><td>Pure arithmetic corridor.</td></tr>
    <tr><td>02 UI Value Roundtrip</td><td>Published</td><td>Published</td><td>Published</td><td>Common surface</td><td>Published</td><td>Published</td><td>Natural <code>widget_value</code> corridor.</td></tr>
    <tr><td>03 UI Property Write</td><td>Published</td><td>Published</td><td>Published</td><td>Common surface</td><td>Published</td><td>Published</td><td>Object-style <code>widget_reference</code> / <code>property_write</code> corridor.</td></tr>
    <tr><td>04 Stateful Feedback Delay</td><td>Published</td><td>Published</td><td>Published</td><td>Common surface</td><td>Published</td><td>Published</td><td>Explicit delay-state corridor.</td></tr>
    <tr><td>05 Bounded UI Accumulator</td><td>Published</td><td>Published</td><td>Published</td><td>Common surface</td><td>Published</td><td>Published</td><td>Primary applicative UI/state/runtime/native reference corridor.</td></tr>
    <tr><td>06 Boolean Value Roundtrip</td><td>Published</td><td>Published</td><td>Published</td><td>Common surface</td><td>Published</td><td>Published</td><td>Boolean scalar <code>.wfrog</code> / Default realization / native bridge pilot.</td></tr>
    <tr><td>07 String Value Roundtrip</td><td>Published</td><td>Published</td><td>Published</td><td>Common surface</td><td>Published</td><td>Published</td><td>String scalar <code>.wfrog</code> / Default realization / native bridge pilot.</td></tr>
  </tbody>
</table>

<hr/>

<h2>Reference Rule-Handoff Matrix</h2>

<table>
  <thead>
    <tr>
      <th>Stage</th>
      <th>Input authority</th>
      <th>Dispatch surface</th>
      <th>Output surface</th>
      <th>Reference documentation</th>
      <th>Current status</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>.frog -&gt; FIR</code></td>
      <td>Canonical source pattern</td>
      <td>recognized source-pattern rule</td>
      <td><code>FIR units[0].kind</code></td>
      <td><code>Implementations/Reference/Deriver/rules/Readme.md</code></td>
      <td>Published and tested</td>
    </tr>
    <tr>
      <td><code>FIR -&gt; lowering</code></td>
      <td><code>frog_fir_unit</code></td>
      <td><code>FIR units[0].kind</code></td>
      <td><code>lowered_units[0].kind</code></td>
      <td><code>Implementations/Reference/Lowerer/rules/Readme.md</code></td>
      <td>Published and tested</td>
    </tr>
    <tr>
      <td><code>lowering -&gt; backend contract</code></td>
      <td><code>frog_lowered_unit</code></td>
      <td><code>lowered_units[0].kind</code></td>
      <td><code>contract.units[0].kind</code></td>
      <td><code>Implementations/Reference/ContractEmitter/</code></td>
      <td>Published and tested</td>
    </tr>
    <tr>
      <td><code>backend contract -&gt; runtime</code></td>
      <td><code>frog_backend_contract</code></td>
      <td><code>contract.units[0].kind</code></td>
      <td>runtime snapshot</td>
      <td><code>Implementations/Reference/Runtime/Readme.md</code></td>
      <td>Published and tested</td>
    </tr>
    <tr>
      <td><code>lowering -&gt; LLVM</code></td>
      <td><code>frog_lowered_unit</code></td>
      <td><code>lowered_units[0].kind</code></td>
      <td><code>module.ll</code></td>
      <td><code>Implementations/Reference/LLVM/rules/Readme.md</code></td>
      <td>Published and tested</td>
    </tr>
    <tr>
      <td><code>native kernel manifest -&gt; runtime bridge</code></td>
      <td>backend-produced native kernel manifest</td>
      <td>manifest-declared entry symbol and ABI surface</td>
      <td>runtime result, diagnostics, and snapshot</td>
      <td><code>Implementations/Reference/Runtime/KernelBridge.md</code></td>
      <td>Published for Examples 05, 06, 07, 08, and 09 with optional LLVM-produced kernel bridge validation</td>
    </tr>
  </tbody>
</table>

<hr/>

<h2>Historical Partial FIR, Lowering, Contract, Runtime, and LLVM Kind Matrix (01–07)</h2>

<table>
  <thead>
    <tr>
      <th>Example</th>
      <th>Derivation rule</th>
      <th>FIR unit kind</th>
      <th>Lowering rule</th>
      <th>Lowered unit kind</th>
      <th>Contract unit kind</th>
      <th>Runtime executor kind</th>
      <th>LLVM proof emitter</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>01 Pure Addition</td><td><code>pure_public_addition</code></td><td><code>pure_dataflow_arithmetic_unit</code></td><td><code>lower_pure_dataflow_arithmetic</code></td><td><code>pure_addition_kernel</code></td><td><code>pure_addition_kernel</code></td><td><code>pure_addition_kernel</code></td><td><code>pure_addition_kernel</code></td></tr>
    <tr><td>02 UI Value Roundtrip</td><td><code>ui_value_roundtrip</code></td><td><code>ui_value_roundtrip_unit</code></td><td><code>lower_ui_value_roundtrip</code></td><td><code>ui_value_roundtrip_kernel</code></td><td><code>ui_value_roundtrip_kernel</code></td><td><code>ui_value_roundtrip_kernel</code></td><td><code>ui_value_roundtrip_kernel</code></td></tr>
    <tr><td>03 UI Property Write</td><td><code>ui_property_write</code></td><td><code>ui_property_write_unit</code></td><td><code>lower_ui_property_write</code></td><td><code>ui_property_write_effect_unit</code></td><td><code>ui_property_write_effect_unit</code></td><td><code>ui_property_write_effect_unit</code></td><td><code>ui_property_write_effect_unit</code></td></tr>
    <tr><td>04 Stateful Feedback Delay</td><td><code>stateful_feedback_delay</code></td><td><code>stateful_feedback_delay_unit</code></td><td><code>lower_stateful_feedback_delay</code></td><td><code>stateful_feedback_delay_kernel</code></td><td><code>stateful_feedback_delay_kernel</code></td><td><code>stateful_feedback_delay_kernel</code></td><td><code>stateful_feedback_delay_kernel</code></td></tr>
    <tr><td>05 Bounded UI Accumulator</td><td><code>bounded_ui_accumulator</code></td><td><code>bounded_stateful_ui_unit</code></td><td><code>lower_bounded_stateful_ui</code></td><td><code>bounded_accumulator_kernel_with_ui_bindings</code></td><td><code>bounded_executable_ui_unit</code></td><td><code>bounded_executable_ui_unit</code></td><td><code>bounded_accumulator_kernel_with_ui_bindings</code></td></tr>
    <tr><td>06 Boolean Value Roundtrip</td><td><code>dedicated artifact check</code></td><td><code>boolean_value_roundtrip_ui_unit</code></td><td><code>dedicated artifact check</code></td><td><code>boolean_value_roundtrip_kernel_with_ui_bindings</code></td><td><code>boolean_value_roundtrip_ui_unit</code></td><td><code>boolean_value_roundtrip_ui_unit</code></td><td><code>boolean_value_roundtrip_kernel_with_ui_bindings</code></td></tr>
    <tr><td>07 String Value Roundtrip</td><td><code>string_value_roundtrip</code></td><td><code>string_value_roundtrip_ui_unit</code></td><td><code>lower_string_value_roundtrip</code></td><td><code>string_value_roundtrip_kernel_with_ui_bindings</code></td><td><code>string_value_roundtrip_ui_unit</code></td><td><code>string_value_roundtrip_ui_unit</code></td><td><code>string_value_roundtrip_kernel_with_ui_bindings</code></td></tr>
  </tbody>
</table>

<hr/>

<h2>Backend Contract Common Surface</h2>

<p>
The earlier Examples <code>01</code> through <code>09</code> corridor documented the following common backend-contract unit surface where published. This historical list is not a complete field-parity or backend-capability claim for Examples 01–47:
</p>

<pre><code>public_io
ui_bindings
execution_kernel
effects
publications
</code></pre>

<hr/>

<h2>Widget Class-Law Matrix</h2>

<table>
  <thead>
    <tr>
      <th>Family</th>
      <th>Class-law document</th>
      <th>Classes</th>
      <th>Current status</th>
      <th>Notes</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>Boolean</td><td><code>Libraries/Widgets/Boolean.md</code></td><td><code>frog.widgets.boolean_control</code>, <code>frog.widgets.boolean_indicator</code></td><td>Published</td><td>Scalar control / indicator baseline.</td></tr>
    <tr><td>String</td><td><code>Libraries/Widgets/String.md</code></td><td><code>frog.widgets.string_control</code>, <code>frog.widgets.string_indicator</code></td><td>Published</td><td>Scalar text control / indicator baseline.</td></tr>
    <tr><td>Button</td><td><code>Libraries/Widgets/Button.md</code></td><td><code>frog.widgets.button</code></td><td>Published</td><td>Command widget baseline.</td></tr>
    <tr><td>Numeric</td><td><code>Libraries/Widgets/Numeric.md</code></td><td><code>frog.widgets.numeric_control</code>, <code>frog.widgets.numeric_indicator</code></td><td>Published</td><td>Scalar numeric control / indicator baseline.</td></tr>
    <tr><td>Enum</td><td><code>Libraries/Widgets/Enum.md</code></td><td><code>frog.widgets.enum_control</code>, <code>frog.widgets.enum_indicator</code></td><td>Published</td><td>Scalar enumeration control / indicator baseline.</td></tr>
    <tr><td>Path</td><td><code>Libraries/Widgets/Path.md</code></td><td><code>frog.widgets.path_control</code>, <code>frog.widgets.path_indicator</code></td><td>Published</td><td>Path value control / indicator baseline.</td></tr>
    <tr><td>Picture</td><td><code>Libraries/Widgets/Picture.md</code></td><td><code>frog.widgets.picture_control</code>, <code>frog.widgets.picture_indicator</code></td><td>Published</td><td>Image payload, pixel metadata, viewport, display, overlay, and pointer posture.</td></tr>
    <tr><td>Waveform Chart</td><td><code>Libraries/Widgets/Chart.md</code></td><td><code>frog.widgets.waveform_chart</code></td><td>Published</td><td>Composite chart class law: history, plots, scales, legends, cursors, palette, scrollbars, overlays.</td></tr>
    <tr><td>Listbox</td><td><code>Libraries/Widgets/Listbox.md</code></td><td><code>frog.widgets.listbox_control</code>, <code>frog.widgets.listbox_indicator</code></td><td>Published</td><td>Item identity, selection, active item, viewport, search/filter, and public item parts.</td></tr>
    <tr><td>Tab</td><td><code>Libraries/Widgets/Tab.md</code></td><td><code>frog.widgets.tab_control</code>, <code>frog.widgets.tab_indicator</code></td><td>Published</td><td>Page identity, selected-page value, header posture, overflow, close/reorder, and page surfaces.</td></tr>
    <tr><td>Tree</td><td><code>Libraries/Widgets/Tree.md</code></td><td><code>frog.widgets.tree_control</code>, <code>frog.widgets.tree_indicator</code></td><td>Published</td><td>Finite hierarchy, node identity, selection, expansion, check state, editing, drag/drop, and node parts.</td></tr>
    <tr><td>Table</td><td><code>Libraries/Widgets/Table.md</code></td><td><code>frog.widgets.table_control</code>, <code>frog.widgets.table_indicator</code></td><td>Published</td><td>Flat tabular value, schema, rows, cells, selection, editing, sorting, filtering, and grid parts.</td></tr>
    <tr><td>Array</td><td><code>Libraries/Widgets/Array.md</code></td><td><code>frog.widgets.array</code></td><td>Published</td><td>Homogeneous collection widget baseline.</td></tr>
    <tr><td>Cluster</td><td><code>Libraries/Widgets/Cluster.md</code></td><td><code>frog.widgets.cluster</code></td><td>Published</td><td>Heterogeneous aggregate widget baseline.</td></tr>
    <tr><td>Label</td><td><code>Libraries/Widgets/Label.md</code></td><td><code>frog.widgets.label</code></td><td>Published</td><td>Support widget baseline.</td></tr>
    <tr><td>Frame</td><td><code>Libraries/Widgets/Frame.md</code></td><td><code>frog.widgets.frame</code></td><td>Published</td><td>Support widget baseline.</td></tr>
    <tr><td>Decorations</td><td><code>Libraries/Widgets/Decorations.md</code></td><td><code>frog.widgets.flat_box</code>, <code>frog.widgets.horizontal_line</code>, <code>frog.widgets.vertical_line</code></td><td>Published</td><td>Decorative non-value baseline.</td></tr>
    <tr><td>Splitter</td><td><code>Libraries/Widgets/Splitter.md</code></td><td><code>frog.widgets.horizontal_splitter</code>, <code>frog.widgets.vertical_splitter</code></td><td>Published</td><td>Layout baseline.</td></tr>
    <tr><td>Subpanel</td><td><code>Libraries/Widgets/Subpanel.md</code></td><td><code>frog.widgets.subpanel</code></td><td>Published</td><td>Embedded-front-panel host baseline.</td></tr>
  </tbody>
</table>

<hr/>

<h2>Default Realization Matrix</h2>

<table>
  <thead>
    <tr>
      <th>Family</th>
      <th>Default document</th>
      <th>Manifest</th>
      <th>Assets</th>
      <th>Current status</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>Boolean</td><td><code>Libraries/Realizations/Default/Boolean.md</code></td><td><code>boolean.default.wfrog</code></td><td>SVG-backed scalar resources</td><td>Published</td></tr>
    <tr><td>String</td><td><code>Libraries/Realizations/Default/String.md</code></td><td><code>string.default.wfrog</code></td><td>SVG-backed scalar resources</td><td>Published</td></tr>
    <tr><td>Button</td><td><code>Libraries/Realizations/Default/Button.md</code></td><td><code>button.default.wfrog</code></td><td>SVG-backed command resources</td><td>Published</td></tr>
    <tr><td>Numeric</td><td><code>Libraries/Realizations/Default/Numeric.md</code></td><td><code>numeric.default.wfrog</code></td><td>SVG-backed scalar resources</td><td>Published</td></tr>
    <tr><td>Enum</td><td><code>Libraries/Realizations/Default/Enum.md</code></td><td><code>enum.default.wfrog</code></td><td>SVG-backed scalar resources</td><td>Published</td></tr>
    <tr><td>Path</td><td><code>Libraries/Realizations/Default/Path.md</code></td><td><code>path.default.wfrog</code></td><td>SVG-backed scalar resources</td><td>Published</td></tr>
    <tr><td>Picture</td><td><code>Libraries/Realizations/Default/Picture.md</code></td><td><code>picture.default.wfrog</code></td><td><code>assets/picture/</code></td><td>Published rectangular image-surface realization.</td></tr>
    <tr><td>Waveform Chart</td><td><code>Libraries/Realizations/Default/Chart.md</code></td><td><code>chart.default.wfrog</code></td><td><code>assets/chart/</code></td><td>Published composite realization with shell, subobjects, composition slots, bindings, and host-native plot allowance.</td></tr>
    <tr><td>Listbox</td><td><code>Libraries/Realizations/Default/Listbox.md</code></td><td><code>listbox.default.wfrog</code></td><td><code>assets/listbox/</code></td><td>Published composite item-list realization with virtual-list host allowance.</td></tr>
    <tr><td>Tab</td><td><code>Libraries/Realizations/Default/Tab.md</code></td><td><code>tab.default.wfrog</code></td><td><code>assets/tab/</code></td><td>Published composite page-navigation realization with page-hosting surfaces.</td></tr>
    <tr><td>Tree</td><td><code>Libraries/Realizations/Default/Tree.md</code></td><td><code>tree.default.wfrog</code></td><td><code>assets/tree/</code></td><td>Published composite hierarchical realization with virtual-tree host allowance.</td></tr>
    <tr><td>Table</td><td><code>Libraries/Realizations/Default/Table.md</code></td><td><code>table.default.wfrog</code></td><td><code>assets/table/</code></td><td>Published composite tabular realization with virtual-grid host allowance.</td></tr>
    <tr><td>Array</td><td><code>Libraries/Realizations/Default/Array.md</code></td><td><code>array.default.wfrog</code></td><td>SVG-backed structured resources</td><td>Published</td></tr>
    <tr><td>Cluster</td><td><code>Libraries/Realizations/Default/Cluster.md</code></td><td><code>cluster.default.wfrog</code></td><td>SVG-backed structured resources</td><td>Published</td></tr>
    <tr><td>Label</td><td><code>Libraries/Realizations/Default/Label.md</code></td><td><code>label.default.wfrog</code></td><td>SVG-backed support resources</td><td>Published</td></tr>
    <tr><td>Frame</td><td><code>Libraries/Realizations/Default/Frame.md</code></td><td><code>frame.default.wfrog</code></td><td>SVG-backed support resources</td><td>Published</td></tr>
    <tr><td>Decorations</td><td><code>Libraries/Realizations/Default/Decorations.md</code></td><td><code>decorations.default.wfrog</code></td><td>SVG-backed decorative resources</td><td>Published</td></tr>
    <tr><td>Splitter</td><td><code>Libraries/Realizations/Default/Splitter.md</code></td><td><code>splitter.default.wfrog</code></td><td>SVG-backed layout resources</td><td>Published</td></tr>
    <tr><td>Subpanel</td><td><code>Libraries/Realizations/Default/Subpanel.md</code></td><td><code>subpanel.default.wfrog</code></td><td>SVG-backed embedded-front-panel host resources</td><td>Published</td></tr>
  </tbody>
</table>

<hr/>

<h2>Reference Validation Matrix</h2>

<table>
  <thead>
    <tr>
      <th>Surface</th>
      <th>Reference path</th>
      <th>Current status</th>
      <th>Validation role</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>Example corridor checks</td><td><code>Implementations/Reference/check_reference_workspace.py</code></td><td>Declared bounded runner</td><td>Runs the Examples 01–15 corridor at each dossier's declared executable depth. The compatibility entry point <code>Pipeline/check_examples01_10_full.py</code> explicitly enumerates those 15 examples; a completed run and its options determine the actual evidence.</td></tr>
    <tr><td>Reference workspace checks</td><td><code>Implementations/Reference/check_reference_workspace.py</code></td><td>Published</td><td>Repository-wide reference workspace hygiene check.</td></tr>
    <tr><td>Reference pytest checks</td><td><code>Implementations/Reference/check_reference_workspace.py --include-pytest</code></td><td>Published</td><td>Protects source-pattern derivation, FIR-kind lowering, lowered-kind contract emission, contract-kind runtime execution, lowered-kind LLVM emission, and unsupported-pattern / unsupported-kind failure behavior.</td></tr>
    <tr><td>Reference native build checks</td><td><code>Implementations/Reference/check_reference_workspace.py --include-llvm-build</code></td><td>Published</td><td>Protects optional clang-backed native proof material for the current LLVM-oriented dossiers when the toolchain is available.</td></tr>
    <tr><td>Native kernel bridge validation</td><td><code>Implementations/Reference/check_reference_workspace.py --include-native-kernel-bridge</code></td><td>Declared optional validation</td><td>Runs the per-example bridge stages explicitly listed by the entry point, including dedicated 05, 06, 11, 12 and 13–15 checks plus Python/Rust consumers. This is not a claim of every target supporting all 47 dossiers.</td></tr>
    <tr><td>Widget layer validator</td><td><code>Implementations/Reference/WidgetValidator/validate_widget_layer.py</code></td><td>Published and strengthened</td><td>Protects widget docs, Default docs, manifests, target classes, resources, SVG part markers, composition references, bindings, and public-part alignment.</td></tr>
  </tbody>
</table>

<hr/>

<h2>Current Widget-Layer Boundary</h2>

<pre><code>Libraries/Widgets/
  -&gt; widget class law

Libraries/Realizations/Default/*.md
  -&gt; Default realization explanation

Libraries/Realizations/Default/*.default.wfrog
  -&gt; machine-readable Default realization manifests

Libraries/Realizations/Default/assets/
  -&gt; SVG templates and subobject resources

Implementations/Reference/WidgetValidator/
  -&gt; non-normative repository hygiene validation
</code></pre>

<p>
The widget layer is organized as a standard-facing surface rather than a collection of isolated documents.
The current implementation priority remains to keep the bounded Examples 01–15 executable corridor, reference checks, widget validation, and version-governance posture coherent. The separate 47-directory example inventory must not be used as a runtime coverage count.
</p>

## 9 December 2026 documentation and SDK checkpoint

Portable Source and FIR remain at `0.1`. The Studio authoring envelope still
uses revisions up to 14. The [authoring profile](../Expression/Studio%20authoring%20document%20profile%20v1.md)
describes the persisted slider appearance, and the [generator guide](../docs/generate-frog.md#verify-the-saved-fixture)
covers fixtures used by test automation.

The SDK update adds Tensor and ONNX operation declarations. The
[importer notes](../Implementations/Importers/README.md#onnx-authoring-in-studio)
identify the wider import profile observed in signed Studio and the bounds of
the standalone source checkpoint. Each execution target still makes its own
admission decision from the graph and its providers.

## 15 December 2026 source checkpoint

Canonical Source and FIR remain at `0.1`. The Studio reader recognizes
draft revisions 0 through 14. The ordinary writer profile covers revisions
2 through 9 and 12 through 14. Reader admission and writer output have
different ranges. Preserve the revision selected by the writer.

The [Studio authoring profile](../Expression/Studio%20authoring%20document%20profile%20v1.md)
describes feedback delay, menu associations and connector bindings. These
are Studio draft fields. They do not change the canonical Source grammar.

## 6 December 2026 source checkpoint

| Surface | Version | Checkpoint scope |
| --- | --- | --- |
| Portable `.frog` | `spec_version: "0.1"` | Existing portable source envelope. |
| Execution IR (FIR) | `0.1` | Existing IR envelope. Admission still depends on the operation, types and target. |
| Studio authoring `.frog` | `draft_revision` through `14` | The writer selects the revision required by the content. The symbolic reference profile now documents the optional `declared_reference_class` flag. |
| Common Frontend | `0.2.0-local`, API `3` | The content identity for this checkpoint is `4d4c43b18b73e7f706cafcba9dc340051ee4c07503b821f704b590d8ad0b23e3`. |

Document integrity and execution admission are evaluated separately. An editable
document can contain an incomplete wire or a value that the selected execution
profile cannot prepare. The [authoring profile](../Expression/Studio%20authoring%20document%20profile%20v1.md#symbolic-references-and-operations)
defines the stored reference metadata and its relation to the target.

## Corpus 0.1-draft.3 — syntax release of 27 November 2026

| Retained feature | Minimum Studio Draft revision | Compatibility |
| --- | --- | --- |
| Explicit width or kind badge visibility for a Waveform or XY legend, or the extended Waveform plot styles | 14 | Default graph styling, legend position and row count keep the revision required by the other features. |
| Native Call wire-driven type, Win32 Boolean representation, or explicit C array field contracts | 14 | A call with the previous ABI vocabulary continues to use revision 7. |
| **To More Specific Class** | 14 | Other Application Control nodes keep their existing minimum. |

The common reader accepts previously saved versions of these documents and
retains their settings. A subsequent save emits revision 14. Readers capped at
13 refuse revision 14 before projecting the document. The ordinary writer
schema reflects the new minimum. Nested widget payloads carry it when required.
See the [Studio writer profile](../Expression/Studio%20authoring%20document%20profile%20v1.md#revision-14-authoring-options)
and the [revision round-trip test](../Implementations/Frontend/tests/frontend_draft_integration.cpp).

FIR keeps version `0.1`. The optional `for_loop_count_profile` selects
`frog.studio.for.count-zero-floor@1` on the Studio-derived For output and is
absent from the strict base For profile. This is a declaration of count
semantics for FIR consumers; ordinary `.frog` documents need no extra envelope
revision for a For Loop. Portable Source retains `spec_version: "0.1"`.

## Corpus 0.1-draft.2 — syntax release of 25 November 2026

| Retained feature | Minimum Studio draft revision | Compatible reader behavior |
| --- | --- | --- |
| Tab member identity mapping or object-form Type Definition recovery baseline | 12 | Readers supporting up to 11 refuse the higher revision. Existing, simpler links keep their prior minimum. |
| Cluster field presentation with `stack_order` or `visual_group` | 13 | Readers supporting up to 12 refuse the higher revision. Each field's logical order and value remain independent of display order and grouping. |
| Typed wire reaching a Variant input or an error wire reaching a loop condition | Existing revision required by the graph | Binding is resolved on the receiver. A conditional For may stop after a completed iteration within its count or auto-indexing limit. |

The shared reader admits revisions 0–13. Canonical Source and FIR retain their
0.1 compatibility identifiers. See the [Studio writer profile](../Expression/Studio%20authoring%20document%20profile%20v1.md)
and the [draft envelope and writer schema tests](../Implementations/Reference/Validator/tests/test_canonical_artifact_boundaries.py).

## Corpus 0.1-draft.1 — syntax release of 22 November 2026

The [Studio authoring profile](../Expression/Studio%20authoring%20document%20profile%20v1.md#envelopes-and-revision-admission)
now specifies Draft **11** for embedded Picture Ring catalogues. Source **0.1**
and FIR **0.1** keep their existing grammar. Ordinary new Studio documents
with storage start at **3**. Class declarations require at least **10**.
The source file's optional `metadata.created_by` and `metadata.saved_by`
record the four-part editor versions. `metadata.program_version` belongs
to the program's author.

## Studio reconciliation — 14 October 2026

The [Studio authoring profile](../Expression/Studio%20authoring%20document%20profile%20v1.md) records readable 2, storage 3, exact integer 4, complex 5, Application Control 6 and Connectivity 7. These existing authoring revisions do not change canonical `spec_version: 0.1` or the specification-corpus version. The snapshot format is separately versioned.
