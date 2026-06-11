/// Optional arguments for [`Widget::configure`].
#[derive(Default)]
pub struct WidgetConfigureArgs<'a, 'py> {
    pub active: Option<bool>,
    pub label: Option<&'a str>,
    pub kind: Option<WidgetKind>,
    pub target: Option<&'a Gadget<'py>>,
}
/// Configure the widget.
pub fn configure(
    &self,
    name: &str,
    args: WidgetConfigureArgs,
) -> PyResult<()>
{
    let py = self.bound().py();
    let call_args = (
        name,
    );
    let kwargs = PyDict::new(py);
    if let Some(v) = args.active {
        kwargs.set_item("active", v)?;
    }
    if let Some(v) = args.label {
        kwargs.set_item("label", v)?;
    }
    if let Some(v) = args.kind {
        kwargs.set_item("kind", v)?;
    }
    if let Some(v) = args.target {
        kwargs.set_item("target", v)?;
    }
    let result = self.bound().call_method("configure", call_args, Some(&kwargs))?;
    Ok(())
}
