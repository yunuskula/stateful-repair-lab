use crate::history::{History, DEPTH, MAX_REV};
use crate::text::MAX_BYTES;
use json::{object, JsonValue};
use std::{fs, io::ErrorKind, path::Path};

const STATE: &str = "folio.json";
const INVALID: &str = "invalid checkpoint";

fn document(value: &JsonValue) -> Result<String, &'static str> {
    value.as_str().filter(|s| s.len() <= MAX_BYTES)
        .map(str::to_owned).ok_or(INVALID)
}

fn documents(value: &JsonValue) -> Result<Vec<String>, &'static str> {
    if !value.is_array() || value.len() > DEPTH {
        return Err(INVALID);
    }
    value.members().map(document).collect()
}

pub fn open() -> Result<History, &'static str> {
    let data = match fs::read_to_string(STATE) {
        Ok(data) => data,
        Err(e) if e.kind() == ErrorKind::NotFound => return Ok(History::default()),
        Err(_) => return Err(INVALID),
    };
    if data.len() > 65_536 {
        return Err(INVALID);
    }
    let v = json::parse(&data).map_err(|_| INVALID)?;
    if !v.is_object() || v.len() != 5 || v["format"].as_u32() != Some(1) {
        return Err(INVALID);
    }
    let undo = documents(&v["undo"])?;
    let mut redo = documents(&v["redo"])?;
    let rev = v["rev"].as_u32().filter(|n| *n <= MAX_REV).ok_or(INVALID)?;
    if undo.len() + redo.len() > DEPTH || (rev as usize) < undo.len() + redo.len() {
        return Err(INVALID);
    }
    redo.reverse();
    Ok(History { text: document(&v["text"])?, rev, undo, redo })
}

pub fn save(h: &History) -> Result<(), &'static str> {
    let next_first: Vec<_> = h.redo.iter().rev().cloned().collect();
    let record = object! {
        format: 1, text: h.text.clone(), rev: h.rev,
        undo: h.undo.clone(), redo: next_first
    };
    let temp = Path::new("folio.tmp");
    fs::write(temp, record.dump()).map_err(|_| "IO")?;
    fs::rename(temp, STATE).map_err(|_| "IO")
}
