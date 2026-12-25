"""Run the fast, game-free Modmee regression checks from any directory."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
CHECKS = ("core", "file_contracts", "runtime", "runner_lock", "pose_chain", "steady_hooks", "steady_dress", "steady_look", "steady_pose", "one_hold", "fast_checks", "save_beside", "slots_beside", "place_loads", "look_head_kept", "pages_cost", "settings_beside", "studio_beside", "folders_beside", "helper_beside", "page_scroll", "menu_size_row", "language_sizes", "language_ini", "language_notes", "pages_beside", "closing_files", "panel_handover", "close_clicks", "settings_lane", "panel_device", "copy_warm", "eye_beside", "eye_says_why", "eye_again", "eye_drawn", "own_eyes", "puton_steps", "rows_once", "row_cost", "smooth_motion", "panel_part", "smooth_keys", "quiet_keys", "mend_0426_keys", "mend_0427_keys", "other_record", "bed_look", "load_picks", "wheel_picture", "hair_shapes", "look_teeth", "look_waits", "own_stays", "undo_clothes", "two_of_one_model", "keys_kept", "log_words", "last_start", "runs_on", "log_reasons", "may_not_show", "long_ticks", "mesh_delivery", "face_refresh", "face_cost", "fault_pages", "tick_guard", "steady_tick", "steady_key", "editor_key_once", "steady_release", "face_hosts", "renderer_call", "iris_renderer", "known_setup", "browser_lifecycle", "iris_any", "barber_swaps",
          "gameplay_idle", "camera_release", "phone_cam", "tick_timing", "pad_rest", "program_places", "trainer_menu", "mirror_beside", "live_editor", "lead_scan", "wardrobe_slices", "rebuild", "wheel", "dress_echo", "sleep_turns", "salon_picks", "change_cover", "piece_on_top", "wrist_cut", "one_place", "kit_parts", "npc_scene", "npc_load", "near_person", "near_words", "near_human", "street_look", "save_keeps_look", "group_pick", "group_memory", "outfit_by_name", "sign_in_title", "failed_pick", "jason_wardrobe", "bed_body", "world_copy", "persistence", "profile_safe", "settings_file", "garment", "preview_trace", "appearance_session", "import_switch", "jason_retry", "jason_timeline", "lucia_style", "tryon", "surprise",
          "palettes", "isolation", "editor_pose", "clothcolour", "face_copy", "copy_modes", "shape_goes_too", "vise_note", "start_note", "panel_seen", "start_look", "start_packs", "undo_keeps_look", "undo_waits", "saved_cut", "notes_beside", "cloth_or_body", "bodysteal", "bodyback", "body_tabs", "sliders", "lucia_apart", "panel_pointer", "steady_panel", "steady_threads", "steady_wait", "script_share", "script_moves",
          "garment_studio", "garment_reader", "garment_finished", "garment_name", "garment_pose", "garment_over", "garment_picture", "character_intake", "finished_model",
          # 0.42.8, one line per check, under the line of its part
          "mend_0428_keys",
          # - clothes and looks in the game
          "cover_fade", "her_clothes", "watch_goes_too",
          # - the Character page and saved looks
          "look_click",
          # - F5 on Linux
          "own_icons", "wine_glow", "panel_closed", "panel_float",
          # - how F5 opens and draws
          "panel_quiet", "panel_tape", "panel_way", "step_asks",
          # - the time while F5 is open, and the way from a person to a saved look
          "clock_still", "sleep_in", "sleep_up", "find_words",
          # - an imported character
          "character_fingers",
          # - what the log says for a test in the game
          # 0.42.9
          "mend_0429_keys", "play_wait", "look_given_up", "look_after_original", "load_without_outfit",
          # 0.43.0
          "mend_0430_keys", "saved_look_clothes", "look_service",
          )


def run(name):
    start = time.monotonic()
    result = subprocess.run(
        [sys.executable, "-B", str(ROOT / "tests" / (name + ".py"))],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    return name, result.returncode, result.stdout, time.monotonic() - start


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-j", "--jobs", type=int, default=3, help="parallel test processes")
    parser.add_argument("--all", action="store_true", help="run every offline suite, including the importer tests")
    parser.add_argument("checks", nargs="*", help="suite names without .py (default: quick checks)")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("jobs must be positive")
    if args.all and args.checks:
        parser.error("choose either --all or individual suite names")
    available = sorted(p.stem for p in (ROOT / "tests").glob("*.py") if not p.name.startswith("_"))
    selected = available if args.all else list(dict.fromkeys(args.checks or CHECKS))
    for name in selected:
        if name not in available:
            parser.error("unknown check " + name)
    failures = []
    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=min(len(selected), args.jobs)) as pool:
        for name, result, output, seconds in pool.map(run, selected):
            if result:
                failures.append(name)
            print(f"[{'FAIL' if result else 'PASS'}] {name} ({seconds:.2f}s)", flush=True)
            print(output.rstrip(), flush=True)
    print(f"Offline checks passed {len(selected)-len(failures)}/{len(selected)} in {time.monotonic()-start:.2f}s")
    if failures:
        print("Failed checks", ", ".join(failures), file=sys.stderr)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
