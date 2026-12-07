mod codec;
mod history;
mod interface;
mod text;

use std::io::{self, BufRead, Read, Write};

fn run() -> Result<(), &'static str> {
    let mut h = codec::open()?;
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    for _ in 0..64 {
        let mut line = Vec::new();
        let n = (&mut input).take(4098).read_until(b'\n', &mut line).map_err(|_| "input")?;
        if n == 0 { return Ok(()); }
        if line.last() == Some(&b'\n') { line.pop(); }
        if line.len() > 4096 { return Err("input limit"); }
        let result = interface::dispatch(&mut h, &line);
        writeln!(output, "{}", interface::response(&h, result)).map_err(|_| "output")?;
        output.flush().map_err(|_| "output")?;
    }
    if input.fill_buf().map_err(|_| "input")?.is_empty() { Ok(()) } else { Err("command limit") }
}

fn main() {
    if let Err(reason) = run() {
        eprintln!("{reason}");
        std::process::exit(2);
    }
}
