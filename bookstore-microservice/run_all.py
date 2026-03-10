"""
run_all.py  —  Khởi động toàn bộ BookStore Microservices trên local terminal
Mỗi service có màu riêng biệt, chạy song song.

Dùng:  python run_all.py
Thoát: Ctrl + C  (tắt tất cả service sạch sẽ)

Yêu cầu: pip install -r requirements.txt  (đã cài trước)
"""

import subprocess
import threading
import os
import sys
import signal
import time
import shutil

# Force UTF-8 output on Windows to avoid UnicodeEncodeError with box-drawing chars
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

# ─────────────────────────────────────────────────────────────────────────────
# Bật ANSI color trên Windows
# ─────────────────────────────────────────────────────────────────────────────
if sys.platform == "win32":
    import ctypes
    kernel32 = ctypes.windll.kernel32
    # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
    kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)

RESET  = "\033[0m"
BOLD   = "\033[1m"
DIM    = "\033[2m"

# ─────────────────────────────────────────────────────────────────────────────
# Màu cho từng service
# ─────────────────────────────────────────────────────────────────────────────
PALETTE = {
    "auth-service":            "\033[95m",   # 🟣 Bright Magenta
    "api-gateway":             "\033[96m",   # 🔵 Bright Cyan
    "customer-service":        "\033[92m",   # 🟢 Bright Green
    "book-service":            "\033[93m",   # 🟡 Bright Yellow
    "cart-service":            "\033[94m",   # 💙 Bright Blue
    "order-service":           "\033[91m",   # 🔴 Bright Red
    "pay-service":             "\033[32m",   # 🟩 Green
    "ship-service":            "\033[33m",   # 🟨 Yellow
    "staff-service":           "\033[34m",   # 🫐 Blue
    "manager-service":         "\033[35m",   # 🟪 Magenta
    "catalog-service":         "\033[36m",   # 🩵 Cyan
    "comment-rate-service":    "\033[37m",   # ⬜ White
    "recommender-ai-service":  "\033[97m",   # ✨ Bright White
}

# ─────────────────────────────────────────────────────────────────────────────
# Danh sách services
# ─────────────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SERVICES = [
    # (tên hiển thị,        thư mục,              port,  cần migrate?)
    ("auth-service",           "auth_service",           8012, True),
    ("customer-service",       "customer_service",       8001, True),
    ("book-service",           "book_service",           8002, False),
    ("cart-service",           "cart_service",           8003, True),
    ("order-service",          "order_service",          8004, False),
    ("pay-service",            "pay_service",            8005, False),
    ("ship-service",           "ship_service",           8006, False),
    ("staff-service",          "staff_service",          8007, False),
    ("manager-service",        "manager_service",        8008, False),
    ("catalog-service",        "catalog_service",        8009, False),
    ("comment-rate-service",   "comment_rate_service",   8010, True),
    ("recommender-ai-service", "recommender_ai_service", 8011, False),
    ("api-gateway",            "api_gateway",            8000, False),
]

PYTHON = sys.executable  # dùng cùng Python đang chạy script này
# Nếu chạy bằng venv, tự động detect đúng python
_venv_py = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".venv", "Scripts", "python.exe")
if os.path.exists(_venv_py):
    PYTHON = os.path.abspath(_venv_py)
print_lock = threading.Lock()
processes: list[subprocess.Popen] = []

# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def cprint(name: str, text: str):
    """In có màu, thread-safe."""
    color = PALETTE.get(name, "")
    label = f"{BOLD}{color}[{name:<26}]{RESET}"
    with print_lock:
        print(f"{label} {color}{text}{RESET}", flush=True)


def stream_output(proc: subprocess.Popen, name: str):
    """Đọc stdout + stderr và in có màu."""
    for line in iter(proc.stdout.readline, b""):
        decoded = line.decode("utf-8", errors="replace").rstrip()
        if decoded:
            cprint(name, decoded)
    proc.stdout.close()


def run_migrate(name: str, service_dir: str) -> bool:
    """Chạy makemigrations + migrate cho service, in kết quả có màu."""
    cprint(name, "⚙  Running migrations...")
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    for cmd in [
        [PYTHON, "manage.py", "makemigrations", "--noinput"],
        [PYTHON, "manage.py", "migrate",         "--noinput"],
    ]:
        result = subprocess.run(
            cmd,
            cwd=service_dir,
            capture_output=True,
            text=True,
            env=env,
        )
        for line in result.stdout.splitlines():
            if line.strip():
                cprint(name, f"  {line}")
        if result.returncode != 0:
            cprint(name, f"  ⚠  migrate error: {result.stderr[:200]}")
            return False
    cprint(name, "✔  Migrations done")
    return True


def start_service(name: str, service_dir: str, port: int, need_migrate: bool):
    """Migrate (se cần) rồi khởi động runserver."""
    full_dir = os.path.join(BASE_DIR, service_dir)
    env = {**os.environ, "PYTHONUNBUFFERED": "1",
           "JWT_SECRET_KEY": "bookstore-jwt-shared-secret-key-2026"}

    if need_migrate:
        run_migrate(name, full_dir)

    cprint(name, f"🚀 Starting on port {port} ...")

    proc = subprocess.Popen(
        [PYTHON, "manage.py", "runserver", f"0.0.0.0:{port}"],
        cwd=full_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=env,
    )
    processes.append(proc)

    # Thread đọc log
    t = threading.Thread(target=stream_output, args=(proc, name), daemon=True)
    t.start()


def shutdown(signum=None, frame=None):
    """Tắt tất cả processes khi Ctrl+C."""
    with print_lock:
        print(f"\n{BOLD}\033[91m{'─'*60}")
        print("  Đang tắt tất cả services...")
        print(f"{'─'*60}{RESET}", flush=True)
    for p in processes:
        try:
            p.terminate()
        except Exception:
            pass
    time.sleep(1)
    for p in processes:
        try:
            p.kill()
        except Exception:
            pass
    with print_lock:
        print(f"{BOLD}\033[92m  ✔  Đã tắt sạch. Tạm biệt!{RESET}", flush=True)
    sys.exit(0)


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

def main():
    signal.signal(signal.SIGINT,  shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    # Banner
    banner = f"""
{BOLD}\033[96m╔══════════════════════════════════════════════════════════╗
║        BookStore Microservices  –  Assignment 06         ║
║            Đang khởi động {len(SERVICES)} services...                 ║
╚══════════════════════════════════════════════════════════╝{RESET}
"""
    print(banner)

    # In legend màu
    print(f"{BOLD}  Legend:{RESET}")
    for name, _, port, _ in SERVICES:
        color = PALETTE.get(name, "")
        print(f"  {BOLD}{color}●{RESET}  {color}{name:<30}{RESET}  → http://localhost:{port}")
    print()

    # Khởi động từng service trong thread riêng
    threads = []
    for name, svc_dir, port, need_migrate in SERVICES:
        t = threading.Thread(
            target=start_service,
            args=(name, svc_dir, port, need_migrate),
            daemon=True,
        )
        threads.append(t)
        t.start()
        time.sleep(0.3)  # Stagger khởi động để tránh port conflict logs lẫn lộn

    print(f"\n{BOLD}\033[92m  ✔  Tất cả services đã khởi động!{RESET}")
    print(f"  📌 API Gateway: {BOLD}http://localhost:8000{RESET}")
    print(f"  📌 Auth Service: {BOLD}http://localhost:8012{RESET}")
    print(f"  Nhấn {BOLD}Ctrl+C{RESET} để tắt tất cả.\n")

    # Giữ main thread sống, theo dõi processes bị crash
    service_procs: dict[str, subprocess.Popen] = {}
    while True:
        time.sleep(2)
        for proc in list(processes):
            if proc.poll() is not None:
                # Tìm tên service tương ứng
                for name, svc_dir, port, _ in SERVICES:
                    full_dir = os.path.join(BASE_DIR, svc_dir)
                    try:
                        if proc.args and str(port) in str(proc.args):
                            cprint(name, f"⚠  Process đã dừng bất ngờ (exit={proc.returncode})")
                            break
                    except Exception:
                        pass


if __name__ == "__main__":
    main()
