//! Read-only folder sizes for Windows. Open each directory once, check the
//! handle for a reparse point, then enumerate through that same handle.
use std::ffi::{c_void, OsString};
use std::fs::OpenOptions;
use std::io;
use std::os::windows::ffi::OsStringExt;
use std::os::windows::fs::{MetadataExt, OpenOptionsExt};
use std::os::windows::io::AsRawHandle;
use std::path::PathBuf;

const FILE_LIST_DIRECTORY: u32 = 1;
const FILE_READ_ATTRIBUTES: u32 = 0x80;
const FILE_FLAG_BACKUP_SEMANTICS: u32 = 0x02000000;
const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x00200000;
const DIRECTORY: u32 = 0x10;
const REPARSE_POINT: u32 = 0x400;
const FILE_FULL_DIRECTORY_INFO: i32 = 14;
const ERROR_NO_MORE_FILES: i32 = 18;

#[link(name = "kernel32")]
extern "system" {
    fn GetFileInformationByHandleEx(
        handle: *mut c_void,
        class: i32,
        data: *mut c_void,
        size: u32,
    ) -> i32;
}

// FILE_FULL_DIR_INFO entries are eight-byte aligned. Read the fixed fields
// from bytes so a truncated record can never produce an out-of-bounds pointer.
#[repr(align(8))]
struct Buffer([u8; 16384]);

fn field<const N: usize>(row: &[u8], offset: usize) -> io::Result<[u8; N]> {
    row.get(offset..offset + N)
        .and_then(|bytes| bytes.try_into().ok())
        .ok_or_else(|| io::ErrorKind::InvalidData.into())
}

fn scan(root: PathBuf) -> io::Result<[u64; 2]> {
    let mut dirs = vec![root];
    let mut buffer = Buffer([0; 16384]);
    let mut bytes = 0u64;
    let mut files = 0u64;
    while let Some(path) = dirs.pop() {
        let handle = match OpenOptions::new()
            .access_mode(FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES)
            .custom_flags(FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT)
            .open(&path)
        {
            Ok(file) => file,
            // Match the Python walk when a directory disappears or is private.
            Err(e)
                if matches!(
                    e.kind(),
                    io::ErrorKind::NotFound | io::ErrorKind::PermissionDenied
                ) =>
            {
                continue
            }
            Err(e) => return Err(e),
        };
        if handle.metadata()?.file_attributes() & (DIRECTORY | REPARSE_POINT) != DIRECTORY {
            continue;
        }
        loop {
            // SAFETY: the handle remains open and the aligned buffer is exclusively
            // borrowed for the duration of this synchronous Windows call.
            let ok = unsafe {
                GetFileInformationByHandleEx(
                    handle.as_raw_handle(),
                    FILE_FULL_DIRECTORY_INFO,
                    buffer.0.as_mut_ptr().cast(),
                    buffer.0.len() as u32,
                )
            };
            if ok == 0 {
                let error = io::Error::last_os_error();
                if error.raw_os_error() == Some(ERROR_NO_MORE_FILES) {
                    break;
                }
                return Err(error);
            }
            let mut row = &buffer.0[..];
            loop {
                let next = u32::from_le_bytes(field(row, 0)?) as usize;
                let attr = u32::from_le_bytes(field(row, 56)?);
                let len = u32::from_le_bytes(field(row, 60)?) as usize;
                let end = 68 + len;
                if len == 0
                    || len % 2 != 0
                    || end > row.len()
                    || (next != 0 && (next < end || next > row.len() || next % 8 != 0))
                {
                    return Err(io::ErrorKind::InvalidData.into());
                }
                if attr & REPARSE_POINT == 0 {
                    if attr & DIRECTORY != 0 {
                        let name: Vec<_> = row[68..end]
                            .chunks_exact(2)
                            .map(|c| u16::from_le_bytes([c[0], c[1]]))
                            .collect();
                        if name != [46] && name != [46, 46] {
                            if name.iter().any(|c| matches!(*c, 0 | 47 | 58 | 92)) {
                                return Err(io::ErrorKind::InvalidData.into());
                            }
                            dirs.push(path.join(OsString::from_wide(&name)));
                        }
                    } else {
                        let size = u64::from_le_bytes(field(row, 40)?);
                        bytes = bytes.checked_add(size).ok_or(io::ErrorKind::InvalidData)?;
                        files += 1;
                    }
                }
                if next == 0 {
                    break;
                }
                row = &row[next..];
            }
        }
    }
    Ok([bytes, files])
}

/// # Safety
/// The caller supplies a valid UTF-16 path and room for two u64 values.
/// Only publish a complete result. The caller retries with Python on failure.
#[no_mangle]
pub unsafe extern "C" fn scan_tree_v1(path: *const u16, len: usize, out: *mut [u64; 2]) -> i32 {
    if path.is_null() || len == 0 || len > 32767 || out.is_null() {
        return 0;
    }
    let name = OsString::from_wide(unsafe { std::slice::from_raw_parts(path, len) });
    match std::panic::catch_unwind(|| scan(PathBuf::from(name))) {
        Ok(Ok(result)) => {
            unsafe { out.write(result) };
            1
        }
        _ => 0,
    }
}
