# Editable project libraries

A `.frlib` is a UTF-8 JSON document with a stable library ID, a version, an ordered member list and optional documentation, icon and friend-library IDs. The file travels with the referenced sources. Its version describes the author's library. The integer `format_version` selects the manifest grammar. The file can be opened from more than one project. [Manifest schema](../schemas/project-library.schema.json)

Each member has its own ID, kind, display name and declared access scope. A virtual folder is represented by a folder member. Its children refer to its ID in `parent_id`. Changing a display name or parent retains the member ID and physical path. For example, a FROG listed under the virtual folder “Operations” can reside in `../src/Init.frog`. The library and files resolve one another relative to the documents on disk.

An owned FROG records `library_id`, `member_id` and `library_path` under `metadata.library_membership`. Its target ID equals its member ID. A class, type definition or sublibrary retains its intrinsic target ID and stores the same membership object at the document root. A class keeps ownership of its methods. A resource such as a PDF can be listed by multiple libraries. Detaching a member removes its ownership record and leaves the source file available.

A FROG receives an export ID when added, including when its current scope restricts use. Lookup uses stable IDs so renaming a library or moving a member in its virtual tree keeps the call bound to its original target. The member path locates the document, and matching ownership establishes its identity. The caller and callee use the callable document's existing connector contract.

The outermost enclosing folder with explicit scope controls its descendants. Folders set to `not_specified` delegate to the next folder or member. A member marked `private` is callable from its own library. A `community` member also accepts callers whose library IDs appear in `friends`. A `public` member accepts external callers. A sublibrary's entry in the parent and its own internal tree have separate scopes.

Distribution uses the package builder, local catalog and immutable version and content identities of `.frp`. An editable manifest can evolve independently of packages already distributed. [Source-document package profile](source-document-libraries.md)
