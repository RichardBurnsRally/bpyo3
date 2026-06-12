pub enum GetElemTarget {
    Weight(Vec<f32>),
    Co(Vec<[f32; 3]>),
    Index(Vec<i32>),
    Steps(Vec<i32>),
    Hide(Vec<bool>),
    Matrix(Vec<[[f32; 2]; 2]>),
}
pub enum SetElemTarget {
    Weight(Vec<f32>),
    Co(Vec<[f32; 3]>),
    Steps(Vec<i32>),
    Hide(Vec<bool>),
    Matrix(Vec<[[f32; 2]; 2]>),
}
impl<'py> HasBpyPropCollectionTargets for Elem<'py> {
    type GetTarget = GetElemTarget;
    type SetTarget = SetElemTarget;
}
impl BpyPropCollectionTarget for GetElemTarget {
    fn attribute_name(&self) -> String {
        match self {
            Self::Weight(_) => "weight".into(),
            Self::Co(_) => "co".into(),
            Self::Index(_) => "index".into(),
            Self::Steps(_) => "steps".into(),
            Self::Hide(_) => "hide".into(),
            Self::Matrix(_) => "matrix".into(),
        }
    }
    fn values(&self) -> TargetValues<'_> {
        match self {
            Self::Weight(v) => TargetValues::F32(v.as_slice()),
            Self::Co(v) => TargetValues::F32(v.as_slice().as_flattened()),
            Self::Index(v) => TargetValues::U32(v.as_slice()),
            Self::Steps(v) => TargetValues::I32(v.as_slice()),
            Self::Hide(v) => TargetValues::Bool(v.as_slice()),
            Self::Matrix(v) => TargetValues::F32(v.as_slice().as_flattened().as_flattened()),
        }
    }
    fn values_mut(&mut self) -> TargetValuesMut<'_> {
        match self {
            Self::Weight(v) => TargetValuesMut::F32(v.as_mut_slice()),
            Self::Co(v) => TargetValuesMut::F32(v.as_mut_slice().as_flattened_mut()),
            Self::Index(v) => TargetValuesMut::U32(v.as_mut_slice()),
            Self::Steps(v) => TargetValuesMut::I32(v.as_mut_slice()),
            Self::Hide(_) => TargetValuesMut::Staged,
            Self::Matrix(v) => TargetValuesMut::F32(v.as_mut_slice().as_flattened_mut().as_flattened_mut()),
        }
    }
    fn set_values(&mut self, values: OwnedTargetValues) -> PyResult<()> {
        match self {
            Self::Weight(v) => {
                let OwnedTargetValues::F32(raw) = values else {
                    return Err(PyValueError::new_err("GetElemTarget::Weight: wrong value kind"));
                };
                *v = raw;
                Ok(())
            },
            Self::Co(v) => {
                let OwnedTargetValues::F32(raw) = values else {
                    return Err(PyValueError::new_err("GetElemTarget::Co: wrong value kind"));
                };
                *v = raw.chunks_exact(3).map(|c| c.try_into().unwrap()).collect();
                Ok(())
            },
            Self::Index(v) => {
                let OwnedTargetValues::U32(raw) = values else {
                    return Err(PyValueError::new_err("GetElemTarget::Index: wrong value kind"));
                };
                *v = raw;
                Ok(())
            },
            Self::Steps(v) => {
                let OwnedTargetValues::I32(raw) = values else {
                    return Err(PyValueError::new_err("GetElemTarget::Steps: wrong value kind"));
                };
                *v = raw;
                Ok(())
            },
            Self::Hide(v) => {
                let OwnedTargetValues::Bool(raw) = values else {
                    return Err(PyValueError::new_err("GetElemTarget::Hide: wrong value kind"));
                };
                *v = raw;
                Ok(())
            },
            Self::Matrix(v) => {
                let OwnedTargetValues::F32(raw) = values else {
                    return Err(PyValueError::new_err("GetElemTarget::Matrix: wrong value kind"));
                };
                let raw: Vec<[f32; 2]> = raw.chunks_exact(2).map(|c| c.try_into().unwrap()).collect();
                *v = raw.chunks_exact(2).map(|c| c.try_into().unwrap()).collect();
                Ok(())
            },
        }
    }
}
impl BpyPropCollectionTarget for SetElemTarget {
    fn attribute_name(&self) -> String {
        match self {
            Self::Weight(_) => "weight".into(),
            Self::Co(_) => "co".into(),
            Self::Steps(_) => "steps".into(),
            Self::Hide(_) => "hide".into(),
            Self::Matrix(_) => "matrix".into(),
        }
    }
    fn values(&self) -> TargetValues<'_> {
        match self {
            Self::Weight(v) => TargetValues::F32(v.as_slice()),
            Self::Co(v) => TargetValues::F32(v.as_slice().as_flattened()),
            Self::Steps(v) => TargetValues::I32(v.as_slice()),
            Self::Hide(v) => TargetValues::Bool(v.as_slice()),
            Self::Matrix(v) => TargetValues::F32(v.as_slice().as_flattened().as_flattened()),
        }
    }
    fn values_mut(&mut self) -> TargetValuesMut<'_> {
        match self {
            Self::Weight(v) => TargetValuesMut::F32(v.as_mut_slice()),
            Self::Co(v) => TargetValuesMut::F32(v.as_mut_slice().as_flattened_mut()),
            Self::Steps(v) => TargetValuesMut::I32(v.as_mut_slice()),
            Self::Hide(_) => TargetValuesMut::Staged,
            Self::Matrix(v) => TargetValuesMut::F32(v.as_mut_slice().as_flattened_mut().as_flattened_mut()),
        }
    }
    fn set_values(&mut self, values: OwnedTargetValues) -> PyResult<()> {
        match self {
            Self::Weight(v) => {
                let OwnedTargetValues::F32(raw) = values else {
                    return Err(PyValueError::new_err("SetElemTarget::Weight: wrong value kind"));
                };
                *v = raw;
                Ok(())
            },
            Self::Co(v) => {
                let OwnedTargetValues::F32(raw) = values else {
                    return Err(PyValueError::new_err("SetElemTarget::Co: wrong value kind"));
                };
                *v = raw.chunks_exact(3).map(|c| c.try_into().unwrap()).collect();
                Ok(())
            },
            Self::Steps(v) => {
                let OwnedTargetValues::I32(raw) = values else {
                    return Err(PyValueError::new_err("SetElemTarget::Steps: wrong value kind"));
                };
                *v = raw;
                Ok(())
            },
            Self::Hide(v) => {
                let OwnedTargetValues::Bool(raw) = values else {
                    return Err(PyValueError::new_err("SetElemTarget::Hide: wrong value kind"));
                };
                *v = raw;
                Ok(())
            },
            Self::Matrix(v) => {
                let OwnedTargetValues::F32(raw) = values else {
                    return Err(PyValueError::new_err("SetElemTarget::Matrix: wrong value kind"));
                };
                let raw: Vec<[f32; 2]> = raw.chunks_exact(2).map(|c| c.try_into().unwrap()).collect();
                *v = raw.chunks_exact(2).map(|c| c.try_into().unwrap()).collect();
                Ok(())
            },
        }
    }
}

