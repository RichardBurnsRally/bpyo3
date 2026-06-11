/// The Ext addon's subtypes of [`PropertyGroup`], recovered from
/// [`SomePropertyGroup::Unknown`] via `TryFrom`.
pub enum ExtPropertyGroup<'py> {
    ExtOther(ExtOther<'py>),
    ExtSettings(ExtSettings<'py>),
}
impl<'py> TryFrom<SomePropertyGroup<'py>> for ExtPropertyGroup<'py> {
    type Error = SomePropertyGroup<'py>;
    fn try_from(v: SomePropertyGroup<'py>) -> Result<Self, Self::Error> {
        let SomePropertyGroup::Unknown(raw) = v else {
            return Err(v);
        };
        let variants: &[(&str, fn(Bound<'py, PyAny>) -> Self)] = &[
            ("ExtOther", |b| Self::ExtOther(ExtOther::unchecked_from_bound(b))),
            ("ExtSettings", |b| Self::ExtSettings(ExtSettings::unchecked_from_bound(b))),
        ];
        let typ: String = match raw.get_type().name().and_then(|n| n.extract()) {
            Ok(typ) => typ,
            Err(_) => return Err(SomePropertyGroup::Unknown(raw)),
        };
        for (name, ctor) in variants {
            if typ == *name {
                return Ok(ctor(raw));
            }
        }
        // Python-defined subclasses don't match by exact name; fall
        // back to isinstance against bpy.types.
        if let Ok(types) = raw.py().import("bpy").and_then(|m| m.getattr("types")) {
            for (name, ctor) in variants {
                if let Ok(cls) = types.getattr(*name) {
                    if raw.is_instance(&cls).unwrap_or(false) {
                        return Ok(ctor(raw));
                    }
                }
            }
        }
        Err(SomePropertyGroup::Unknown(raw))
    }
}
