# Запуск компонентов проекта из Python
import sys, subprocess, os
cmd = sys.argv[1] if len(sys.argv)>1 else "server"
if cmd == "server":
    subprocess.check_call([sys.executable, "webapp/app.py"])
elif cmd == "build":
    subprocess.check_call([sys.executable, "backend/compute_analytics.py"])
elif cmd == "simulate":
    n = int(sys.argv[2]) if len(sys.argv)>2 else 5000
    subprocess.check_call([sys.executable, "backend/simulate_matches.py", str(n)])
else:
    print("Commands: server | build | simulate [n]")
