//! Smoke test against a real blender, via the `bpy` pip module in .venv.
//! Run with ./test.sh (needs PYO3_PYTHON and a target matching the wheel's
//! architecture). Runs as a plain main() because bpy must stay on the main
//! thread and blender only initializes once per process.

use bpyo3::*;
use pyo3::prelude::*;

fn main() {
    Python::initialize();
    let code = match Python::attach(run) {
        Ok(()) => {
            println!("smoke test passed");
            0
        }
        Err(e) => {
            eprintln!("smoke test FAILED: {e}");
            1
        }
    };
    // Skip atexit handlers: blender does not tear down cleanly when
    // embedded (it segfaults after the test has already finished).
    unsafe { libc::_exit(code) }
}

fn run(py: Python<'_>) -> PyResult<()> {
    // Make the venv (which holds the bpy wheel) importable from the
    // embedded interpreter. The interpreter is the venv's base python, so
    // its version names the venv's site-packages directory (on posix;
    // windows venvs use a flat Lib/site-packages).
    let v = py.version_info();
    let site_packages = if cfg!(windows) {
        format!("{}/.venv/Lib/site-packages", env!("CARGO_MANIFEST_DIR"))
    } else {
        format!(
            "{}/.venv/lib/python{}.{}/site-packages",
            env!("CARGO_MANIFEST_DIR"),
            v.major,
            v.minor,
        )
    };
    py.import("sys")?
        .getattr("path")?
        .call_method1("insert", (0, site_packages))?;

    let bpy = Bpy::import(py)?;

    // The bindings are generated against a pinned blender version
    // (.blender-version); fail loudly on drift.
    let version: (i64, i64, i64) = py
        .import("bpy")?
        .getattr("app")?
        .getattr("version")?
        .extract()?;
    assert_eq!(
        version, GENERATED_FOR_BLENDER,
        "bpy wheel drifted from the bindings pin"
    );

    let data = bpy.data()?;

    // Collection access over the factory startup scene.
    let objects = data.get_objects()?;
    assert!(objects.len()? >= 1);
    let cube = objects.get("Cube")?.expect("factory scene has a Cube");
    assert_eq!(cube.get_name()?, "Cube");
    let names: Vec<String> = objects
        .iter()
        .map(|o| o.and_then(|o| o.get_name()))
        .collect::<PyResult<_>>()?;
    assert!(names.contains(&"Cube".to_string()));
    assert!(!objects.is_empty()?);
    let mut seen_cube = false;
    for obj in &objects {
        seen_cube |= obj?.get_name()? == "Cube";
    }
    assert!(seen_cube);
    assert!(objects.get("NoSuchObject")?.is_none());
    assert!(objects.get_index(0)?.is_some());
    assert!(objects.get_index(999)?.is_none());

    // unbind/bind roundtrip through a GIL-independent handle.
    let cube_py: ObjectPy = cube.clone().unbind();
    let rebound = cube_py.bind(py);
    assert_eq!(rebound.get_name()?, "Cube");

    // Primitive property roundtrip.
    cube.set_location([1.0, 2.0, 3.0])?;
    assert_eq!(cube.get_location()?, [1.0, 2.0, 3.0]);

    // Enum roundtrip.
    cube.set_rotation_mode(ObjectRotationModeItems::AxisAngle)?;
    assert_eq!(
        cube.get_rotation_mode()?,
        ObjectRotationModeItems::AxisAngle
    );

    // Pointer property returning a trait object.
    let Some(SomeID::Mesh(mesh)) = cube.get_data()? else {
        panic!("Cube data should be a Mesh");
    };

    // foreach_get / foreach_set roundtrip on vertex coordinates.
    let mut vertices = mesh.get_vertices()?;
    let n = vertices.len()?;
    assert_eq!(n, 8, "default cube has 8 vertices");
    let mut target = GetMeshVertexTarget::Co(vec![[0.0; 3]; n]);
    vertices.foreach_get(&mut target)?;
    let GetMeshVertexTarget::Co(mut coords) = target else {
        unreachable!()
    };
    assert!(coords.iter().flatten().all(|v| v.abs() == 1.0));
    for co in coords.iter_mut() {
        co[2] *= 2.0;
    }
    vertices.foreach_set(SetMeshVertexTarget::Co(coords))?;
    let mut target = GetMeshVertexTarget::Co(vec![[0.0; 3]; n]);
    vertices.foreach_get(&mut target)?;
    let GetMeshVertexTarget::Co(coords) = target else {
        unreachable!()
    };
    assert!(coords.iter().all(|co| co[2].abs() == 2.0));

    // The zero-copy buffer: verify the Py_buffer metadata python sees, and
    // that blender accepts it directly (no fallback path involved here).
    let sample = vec![1.0f32, 2.0, 3.0];
    with_foreach_buffer(py, sample.as_ptr() as *mut u8, 3, 4, b"f\0", true, |mv| -> PyResult<()> {
        assert_eq!(mv.getattr("format")?.extract::<String>()?, "f");
        assert_eq!(mv.getattr("itemsize")?.extract::<usize>()?, 4);
        assert_eq!(mv.len()?, 3);
        assert_eq!(mv.get_item(1)?.extract::<f32>()?, 2.0);
        Ok(())
    })??;
    let mut staging = vec![0f32; n * 3];
    with_foreach_buffer(
        py,
        staging.as_mut_ptr() as *mut u8,
        staging.len(),
        4,
        b"f\0",
        false,
        |buf| vertices.bound().call_method1("foreach_get", ("co", buf)).map(|_| ()),
    )??;
    assert!(staging.iter().all(|v| v.abs() == 1.0 || v.abs() == 2.0));

    // foreach on unsigned int ('I' buffer) and bool ('?' buffer) targets.
    let mut target = GetMeshVertexTarget::Index(vec![0; n]);
    vertices.foreach_get(&mut target)?;
    let GetMeshVertexTarget::Index(indices) = target else {
        unreachable!()
    };
    assert_eq!(indices, (0..8).collect::<Vec<i32>>());
    let pattern: Vec<bool> = (0..8).map(|i| i % 2 == 0).collect();
    vertices.foreach_set(SetMeshVertexTarget::Select(pattern.clone()))?;
    let mut target = GetMeshVertexTarget::Select(vec![false; n]);
    vertices.foreach_get(&mut target)?;
    let GetMeshVertexTarget::Select(selected) = target else {
        unreachable!()
    };
    assert_eq!(selected, pattern);

    // foreach on a signed int prop ('i' buffer): timeline marker frames.
    let scene = bpy.context()?.get_scene()?;
    let mut markers = scene.get_timeline_markers()?;
    for (i, name) in ["a", "b", "c"].iter().enumerate() {
        markers.new(name, Some(i as i32))?;
    }
    let frames = vec![5, 42, 250];
    markers.foreach_set(SetTimelineMarkerTarget::Frame(frames.clone()))?;
    let mut target = GetTimelineMarkerTarget::Frame(vec![0; frames.len()]);
    markers.foreach_get(&mut target)?;
    let GetTimelineMarkerTarget::Frame(read) = target else {
        unreachable!()
    };
    assert_eq!(read, frames);

    // foreach fallback path: byte colors are floats in RNA but raw u8 in
    // blender, so the buffer is rejected and the boxed-list path runs
    // (0.0/1.0 quantize exactly through u8, so the roundtrip is exact).
    let attr: ByteColorAttribute =
        mesh.get_attributes()?.new("smoke-col", AttributeDomainItems::Point)?;
    let colors = vec![[1.0f32, 0.0, 1.0, 1.0]; n];
    let mut color_data = attr.get_data()?;
    color_data.foreach_set(SetByteColorAttributeValueTarget::Color(colors.clone()))?;
    let mut target = GetByteColorAttributeValueTarget::Color(vec![[0.0; 4]; n]);
    color_data.foreach_get(&mut target)?;
    let GetByteColorAttributeValueTarget::Color(read) = target else {
        unreachable!()
    };
    assert_eq!(read, colors);

    // Type-directed modifier creation; also pins the Surface/SurfaceDeform
    // mapping which was once swapped in the generator.
    let modifiers = cube.get_modifiers()?;
    let subsurf: SubsurfModifier = modifiers.new("smoke-subsurf")?;
    assert_eq!(subsurf.get_type()?, ObjectModifierTypeItems::Subsurf);
    let surface_deform: SurfaceDeformModifier = modifiers.new("smoke-sd")?;
    assert_eq!(
        surface_deform.get_type()?,
        ObjectModifierTypeItems::SurfaceDeform
    );

    // Creating data: generic object_data argument (the .bound() design).
    let new_mesh = data.get_meshes()?.new("smoke-mesh")?;
    let new_obj = data.get_objects()?.new("smoke-object", Some(&new_mesh))?;
    assert_eq!(new_obj.get_name()?, "smoke-object");

    if std::env::var_os("BPYO3_BENCH").is_some() {
        bench(&data, &cube)?;
    }

    Ok(())
}

/// Opt-in micro benchmarks (BPYO3_BENCH=1; combine with `./test.sh --release`
/// for meaningful numbers). Not asserted on, just printed.
fn bench(data: &BlendData<'_>, cube: &Object<'_>) -> PyResult<()> {
    use std::time::Instant;

    let mesh = data.get_meshes()?.new("bench-mesh")?;
    let mut vertices = mesh.get_vertices()?;
    vertices.add(1_000_000)?;
    let n = vertices.len()?;

    let mut best = f64::MAX;
    for _ in 0..3 {
        let mut target = GetMeshVertexTarget::Co(vec![[0.0; 3]; n]);
        let t = Instant::now();
        vertices.foreach_get(&mut target)?;
        best = best.min(t.elapsed().as_secs_f64());
        std::hint::black_box(&target);
    }
    println!("bench: foreach_get co x{n}: {:.2}ms", best * 1e3);

    let coords = vec![[0.5f32; 3]; n];
    let mut best = f64::MAX;
    for _ in 0..3 {
        let target = SetMeshVertexTarget::Co(coords.clone());
        let t = Instant::now();
        vertices.foreach_set(target)?;
        best = best.min(t.elapsed().as_secs_f64());
    }
    println!("bench: foreach_set co x{n}: {:.2}ms", best * 1e3);

    let t = Instant::now();
    for _ in 0..100_000 {
        std::hint::black_box(cube.get_location()?);
    }
    println!("bench: get_location x100k: {:.2}ms", t.elapsed().as_secs_f64() * 1e3);

    let t = Instant::now();
    for _ in 0..100_000 {
        cube.set_location([1.0, 2.0, 3.0])?;
    }
    println!("bench: set_location x100k: {:.2}ms", t.elapsed().as_secs_f64() * 1e3);

    Ok(())
}
