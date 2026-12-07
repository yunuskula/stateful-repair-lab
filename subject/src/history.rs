use crate::text::{apply, Splice};

pub const DEPTH: usize = 32;
pub const MAX_REV: u32 = 65_535;

#[derive(Default)]
pub struct History {
    pub text: String,
    pub rev: u32,
    pub undo: Vec<String>,
    pub redo: Vec<String>,
}

impl History {
    pub fn check(&self, base: u32) -> Result<(), &'static str> {
        if base != self.rev {
            return Err("STALE");
        }
        if self.rev == MAX_REV {
            return Err("LIMIT");
        }
        Ok(())
    }

    pub fn edit(&mut self, edits: &[Splice]) -> Result<(), &'static str> {
        let mut draft = self.text.clone();
        for edit in edits {
            apply(&mut draft, edit)?;
        }
        if self.undo.len() == DEPTH {
            return Err("LIMIT");
        }
        self.undo.push(std::mem::replace(&mut self.text, draft));
        self.redo.clear();
        self.rev += 1;
        Ok(())
    }

    pub fn travel(&mut self, forward: bool) -> Result<(), &'static str> {
        let (source, target, empty) = if forward {
            (&mut self.redo, &mut self.undo, "NO_REDO")
        } else {
            (&mut self.undo, &mut self.redo, "NO_UNDO")
        };
        let next = source.pop().ok_or(empty)?;
        target.push(std::mem::replace(&mut self.text, next));
        self.rev += 1;
        Ok(())
    }
}
