use crate::{codec, history::History, text::Splice};
use json::{object, JsonValue};

fn fields(value: &JsonValue, n: usize) -> Result<(), &'static str> {
    if value.is_array() && value.len() == n { Ok(()) } else { Err("COMMAND") }
}

fn number(value: &JsonValue) -> Result<u32, &'static str> {
    value.as_u32().ok_or("COMMAND")
}

pub fn dispatch(h: &mut History, line: &[u8]) -> Result<(), &'static str> {
    let line = std::str::from_utf8(line).map_err(|_| "COMMAND")?;
    let cmd = json::parse(line).map_err(|_| "COMMAND")?;
    match cmd[0].as_str() {
        Some("read") => fields(&cmd, 1),
        Some("checkpoint") => { fields(&cmd, 1)?; codec::save(h) }
        Some(op @ ("undo" | "redo")) => {
            fields(&cmd, 2)?;
            h.check(number(&cmd[1])?)?;
            h.travel(op == "redo")
        }
        Some("edit") => {
            fields(&cmd, 3)?;
            let base = number(&cmd[1])?;
            let group = &cmd[2];
            if !group.is_array() || !(1..=8).contains(&group.len()) {
                return Err("COMMAND");
            }
            let mut edits = Vec::new();
            for raw in group.members() {
                fields(raw, 3)?;
                edits.push(Splice {
                    start: number(&raw[0])? as usize,
                    end: number(&raw[1])? as usize,
                    insert: raw[2].as_str().ok_or("COMMAND")?.to_owned(),
                });
            }
            h.check(base)?;
            h.edit(&edits)
        }
        _ => Err("COMMAND"),
    }
}

pub fn response(h: &History, result: Result<(), &'static str>) -> String {
    object! {
        status: result.err().unwrap_or("OK"), text: h.states[h.cursor].clone(),
        rev: h.rev, undo: h.cursor, redo: h.states.len() - h.cursor - 1
    }.dump()
}
