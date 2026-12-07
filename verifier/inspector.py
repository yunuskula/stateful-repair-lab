"""Decode the observable checkpoint independently of the Rust codec."""
import json
from staging import pairs


def strict(data):
    def invalid_number(_):
        raise ValueError("integer wire field required")
    return json.loads(data.decode("utf-8"), object_pairs_hook=pairs,
                      parse_float=invalid_number, parse_constant=invalid_number)


def inspect(data):
    if len(data) > 65536:
        raise ValueError("checkpoint size")
    obj = strict(data)
    if type(obj) != dict or set(obj) != {"format", "rev", "text", "undo", "redo"}:
        raise ValueError("checkpoint keys")
    if type(obj["format"]) != int or obj["format"] != 1:
        raise ValueError("checkpoint version")
    if type(obj["rev"]) != int or not 0 <= obj["rev"] <= 65535:
        raise ValueError("checkpoint clock")
    past, future = obj["undo"], obj["redo"]
    if type(past) != list or type(future) != list or len(past) + len(future) > min(32, obj["rev"]):
        raise ValueError("checkpoint branch")
    for text in [obj["text"], *past, *future]:
        if type(text) != str or len(text.encode()) > 256:
            raise ValueError("checkpoint document")
    return obj


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path)
    with p.parse_args().file.open("rb") as f:
        print(json.dumps(inspect(f.read(65537)), ensure_ascii=True, sort_keys=True))
