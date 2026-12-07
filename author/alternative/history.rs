use crate::text::{apply, Splice};

pub const DEPTH: usize = 32;
pub const MAX_REV: u32 = 65_535;

// The cursor indexes the current snapshot in chronological order.
pub struct History {
    pub states: Vec<String>,
    pub cursor: usize,
    pub rev: u32,
}

impl Default for History {
    fn default() -> Self {
        Self { states: vec![String::new()], cursor: 0, rev: 0 }
    }
}

impl History {
    pub fn check(&self, base: u32) -> Result<(), &'static str> {
        match (base == self.rev, self.rev == MAX_REV) {
            (false, _) => Err("STALE"),
            (true, true) => Err("LIMIT"),
            _ => Ok(()),
        }
    }

    pub fn edit(&mut self, edits: &[Splice]) -> Result<(), &'static str> {
        let mut next = self.states[self.cursor].clone();
        for splice in edits { apply(&mut next, splice)?; }
        if self.cursor == DEPTH { return Err("LIMIT"); }
        self.states.truncate(self.cursor + 1);
        self.states.push(next);
        self.cursor += 1;
        self.rev += 1;
        Ok(())
    }

    pub fn travel(&mut self, forward: bool) -> Result<(), &'static str> {
        if forward {
            if self.cursor + 1 == self.states.len() { return Err("NO_REDO"); }
            self.cursor += 1;
        } else {
            self.cursor = self.cursor.checked_sub(1).ok_or("NO_UNDO")?;
        }
        self.rev += 1;
        Ok(())
    }
}
