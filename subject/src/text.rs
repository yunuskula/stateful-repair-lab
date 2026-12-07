pub const MAX_BYTES: usize = 256;

pub struct Splice {
    pub start: usize,
    pub end: usize,
    pub insert: String,
}

pub fn apply(text: &mut String, edit: &Splice) -> Result<(), &'static str> {
    if edit.start > edit.end || edit.end > text.len() {
        return Err("RANGE");
    }
    if !text.is_char_boundary(edit.start) || !text.is_char_boundary(edit.end) {
        return Err("BOUNDARY");
    }
    if text.len() - (edit.end - edit.start) + edit.insert.len() > MAX_BYTES {
        return Err("SIZE");
    }
    text.replace_range(edit.start..edit.end, &edit.insert);
    Ok(())
}
