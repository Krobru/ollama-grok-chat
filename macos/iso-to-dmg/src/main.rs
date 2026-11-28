use std::{env, fs, process};
use udif::{CompressionMethod, DmgBuilder};

fn main() {
    let mut args = env::args().skip(1);
    let iso_path = match args.next() {
        Some(p) => p,
        None => {
            eprintln!("usage: iso-to-dmg <image.iso> <sortie.dmg>");
            process::exit(2);
        }
    };
    let dmg_path = match args.next() {
        Some(p) => p,
        None => {
            eprintln!("usage: iso-to-dmg <image.iso> <sortie.dmg>");
            process::exit(2);
        }
    };
    let data = fs::read(&iso_path).unwrap_or_else(|e| {
        eprintln!("lecture {iso_path}: {e}");
        process::exit(1);
    });
    DmgBuilder::new()
        .compression(CompressionMethod::Zlib)
        .compression_level(9)
        .add_partition("ISO/9660", data)
        .build(&dmg_path)
        .unwrap_or_else(|e| {
            eprintln!("écriture {dmg_path}: {e}");
            process::exit(1);
        });
    println!("DMG écrit : {dmg_path}");
}
