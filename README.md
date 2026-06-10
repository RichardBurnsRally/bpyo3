# bpyo3

Generated Rust bindings to Blender's `bpy` python API, via [pyo3].

`generate.py` walks Blender's RNA type information (`_rna_info.BuildRNAInfo`)
and emits one Rust module per type into `src/generated/` (~2700 files,
checked in). The handwritten core lives in `src/traits.rs` and `src/lib.rs`.

[pyo3]: https://pyo3.rs

## Version pin

The bindings are specific to one Blender version: **5.0.1** (and a Python 3.11
ABI, `abi3-py311`). The pin lives in two places:

- `requirements.txt` — the `bpy` pip wheel used for regeneration and tests
- `EXPECTED_BLENDER_VERSION` in `generate.py` — generation refuses to run
  under any other Blender

When bumping the version, also review the `MANUAL PATCHES` section of
`generate.py`: it encodes hand-maintained knowledge that is not derivable
from the RNA data and can rot across Blender releases.

## The repo ecosystem

```
bpyo3 (this repo)
  ↑ path dependency
rbr_blender_track_io        (rbrust workspace: ../rbrust/<checkout>/)
  ↑ compiled extension module, copied into the addon package
rbr_track_addon             (../blender-rbr-track-addon/<checkout>/)
```

The addon registers RBR types (`RBRSceneSettings`, …) which are part of these
bindings, so **regeneration needs the addon**, the addon needs the compiled
`rbr_blender_track_io`, and that needs bpyo3 to compile — keep that loop in
mind when making breaking changes to the generated API.

## Regenerating the bindings

```
./regen.sh
```

This creates a python 3.11 venv with the pinned `bpy` wheel, registers the
RBR addon from `../blender-rbr-track-addon/master` (override with
`RBR_ADDON_DIR`; only the `rbr_track_addon` package is exposed to the import
system), opens `gen.blend`, and runs `generate.py`. Output is deterministic
(`PYTHONHASHSEED=0`): re-running on unchanged inputs produces a zero diff,
so `git diff src/generated` after a regen shows exactly the effect of your
generator change.

Notes:
- the addon compiles GPU shaders at import time, which is impossible
  headless; `regen.py` stubs those calls (see the TODO there)
- the addon's compiled `rbr_blender_track_io` must be present in the addon
  package for the platform you're on (see below)

## Tests

```
./test.sh
```

Runs `tests/smoke.rs` against real Blender (the same venv wheel): collection
access, property/enum roundtrips, `SomeID` downcasting, unbind/bind handles,
zero-copy `foreach_get`/`foreach_set` on f32/i64/bool targets, and
type-directed `modifiers.new::<T>()`.

The test is a single `harness = false` binary because `bpy` must stay on the
main thread and Blender initializes once per process. It exits via
`libc::_exit` because embedded Blender segfaults in its own atexit teardown
*after* the tests have finished.

## Building rbr_blender_track_io (macOS)

The consumer crate is normally built on Windows (`.dll` copied as `.pyd`).
On a mac, watch out for a Rosetta-default rustup; build for the wheel's real
architecture and skip linking libpython:

```
cd ../rbrust/<checkout>
RUSTFLAGS="-C link-arg=-undefined -C link-arg=dynamic_lookup" \
PYO3_PYTHON=path/to/bpyo3/.venv/bin/python \
cargo build --release --package rbr_blender_track_io \
  --target aarch64-apple-darwin --features pyo3/extension-module
cp target/aarch64-apple-darwin/release/librbr_blender_track_io.dylib \
  ../blender-rbr-track-addon/<checkout>/rbr_track_addon/rbr_blender_track_io.so
```

## Design notes

- Generated types are `Bound<'py, PyAny>` wrappers: `Mesh<'py>(pub Bound<..>)`.
  Each has a GIL-independent companion `MeshPy` (`unbind()` / `bind(py)`)
  for storing handles across GIL scopes.
- Functions taking abstract bpy types are generic over `T: IsX<'py>` and pass
  `v.bound()` to python internally. Do not add `&T: IntoPyObject` bounds to
  generated generics: they cause trait-solver overflow (E0275) at ordinary
  call sites and force viral where-clauses on callers.
- `foreach_get`/`foreach_set` use the buffer protocol for zero-copy
  transfers (`ForeachBuffer` in `traits.rs`, handed to blender through a
  `memoryview` since blender rejects arbitrary buffer exporters). Props
  whose raw type is not f32/i32/bool fall back to a boxed-list path.
- Non-nullable pointer getters check for python `None` and error with the
  property name rather than wrapping `None` silently.
- `SomeX` enums (closed sets of concrete subtypes) match on the exact python
  type name and fall back to `isinstance` checks so python-defined
  subclasses (e.g. addon types) still resolve.
