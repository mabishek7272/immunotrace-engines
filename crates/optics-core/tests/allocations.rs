use optics_core::{preprocess::*, *};
use std::{
    alloc::{GlobalAlloc, Layout, System},
    cell::Cell,
};
struct Tracked;
thread_local! {static ENABLED:Cell<bool>=const{Cell::new(false)};static CALLS:Cell<usize>=const{Cell::new(0)};}
unsafe impl GlobalAlloc for Tracked {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        let _ = ENABLED.try_with(|on| {
            if on.get() {
                let _ = CALLS.try_with(|n| n.set(n.get() + 1));
            }
        });
        unsafe { System.alloc(l) }
    }
    unsafe fn dealloc(&self, p: *mut u8, l: Layout) {
        unsafe { System.dealloc(p, l) }
    }
}
#[global_allocator]
static ALLOCATOR: Tracked = Tracked;
#[test]
fn preprocess_and_cache_construction_allocate_nothing() {
    let mut o = Output::default();
    forward_into(&State::default(), Revision::A, &mut o).unwrap();
    let m = Measurements::from(&o);
    CALLS.with(|n| n.set(0));
    ENABLED.with(|v| v.set(true));
    let p = Preprocessor::new();
    let result = p.process(&m, Telemetry::default(), Revision::A);
    ENABLED.with(|v| v.set(false));
    assert!(result.is_ok());
    assert_eq!(CALLS.with(Cell::get), 0);
}
