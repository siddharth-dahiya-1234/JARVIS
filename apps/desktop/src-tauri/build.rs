use std::fs;
use std::path::PathBuf;

fn ensure_windows_icon() {
    if !cfg!(target_os = "windows") {
        return;
    }

    let manifest_dir = PathBuf::from(std::env::var_os("CARGO_MANIFEST_DIR").expect("manifest dir"));
    let icon_dir = manifest_dir.join("icons");
    let icon_path = icon_dir.join("icon.ico");
    if icon_path.is_file() {
        return;
    }

    fs::create_dir_all(&icon_dir).expect("create Tauri icon directory");

    // A minimal 32x32, 32-bit BGRA ICO. This keeps clean source checkouts
    // buildable on Windows without requiring a binary asset to be committed.
    let width = 32u32;
    let height = 32u32;
    let pixel_bytes = width * height * 4;
    let mask_stride = ((width + 31) / 32) * 4;
    let mask_bytes = mask_stride * height;
    let image_bytes = 40 + pixel_bytes + mask_bytes;

    let mut ico = Vec::with_capacity(22 + image_bytes as usize);
    ico.extend_from_slice(&0u16.to_le_bytes());
    ico.extend_from_slice(&1u16.to_le_bytes());
    ico.extend_from_slice(&1u16.to_le_bytes());

    ico.push(width as u8);
    ico.push(height as u8);
    ico.push(0);
    ico.push(0);
    ico.extend_from_slice(&1u16.to_le_bytes());
    ico.extend_from_slice(&32u16.to_le_bytes());
    ico.extend_from_slice(&image_bytes.to_le_bytes());
    ico.extend_from_slice(&22u32.to_le_bytes());

    ico.extend_from_slice(&40u32.to_le_bytes());
    ico.extend_from_slice(&(width as i32).to_le_bytes());
    ico.extend_from_slice(&((height * 2) as i32).to_le_bytes());
    ico.extend_from_slice(&1u16.to_le_bytes());
    ico.extend_from_slice(&32u16.to_le_bytes());
    ico.extend_from_slice(&0u32.to_le_bytes());
    ico.extend_from_slice(&pixel_bytes.to_le_bytes());
    ico.extend_from_slice(&2835i32.to_le_bytes());
    ico.extend_from_slice(&2835i32.to_le_bytes());
    ico.extend_from_slice(&0u32.to_le_bytes());
    ico.extend_from_slice(&0u32.to_le_bytes());

    // Opaque dark navy pixels with a cyan central mark.
    for y in 0..height {
        for x in 0..width {
            let center = (x as i32 - 16).pow(2) + (y as i32 - 16).pow(2) < 85;
            let (b, g, r) = if center { (220u8, 190u8, 65u8) } else { (28u8, 17u8, 8u8) };
            ico.extend_from_slice(&[b, g, r, 255]);
        }
    }
    ico.resize(ico.len() + mask_bytes as usize, 0);
    fs::write(&icon_path, ico).expect("write generated Windows icon");
}

fn main() {
    ensure_windows_icon();
    tauri_build::build()
}
