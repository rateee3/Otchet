import subprocess
import os
import sys
import time
import signal
import threading

def run_service(script_path, port, service_name):
    """Запуск сервиса в отдельном процессе"""
    python_path = sys.executable
    full_path = os.path.join(os.path.dirname(__file__), script_path)
    
    if not os.path.exists(full_path):
        print(f"[ERROR] File {full_path} not found!")
        return None
    
    print(f"[START] {service_name} on port {port}")
    
    process = subprocess.Popen(
        [python_path, full_path],
        cwd=os.path.dirname(full_path),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )
    
    def read_output():
        for line in process.stdout:
            print(f"[{service_name}] {line.rstrip()}")
    
    threading.Thread(target=read_output, daemon=True).start()
    
    return process

def stop_services(processes):
    """Остановка всех сервисов"""
    print("\n[STOP] Stopping all services...")
    for i, process in enumerate(processes):
        if process and process.poll() is None:
            try:
                process.terminate()
                print(f"   Stopped process {i+1}")
            except:
                try:
                    process.kill()
                except:
                    pass

if __name__ == '__main__':
    current_dir = os.path.dirname(__file__)
    print(f"[DIR] Current directory: {current_dir}")
    print("=" * 60)
    print("[START] MICROSERVICES ARCHITECTURE")
    print("=" * 60)
    
    services = [
        ('auth-service/app.py', 5001, 'Auth Service'),
        ('preferences-service/app.py', 5002, 'Preferences Service'),
        ('news-service/app.py', 5003, 'News Service'),
        ('feed-service/app.py', 5004, 'Feed Service'),
        ('history-service/app.py', 5005, 'History Service'),
        ('comments-service/app.py', 5006, 'Comments Service'),
        ('app.py', 5000, 'API Gateway'),
    ]
    
    processes = []
    
    try:
        print("\n[INIT] Initializing services...\n")
        for service_path, port, service_name in services:
            process = run_service(service_path, port, service_name)
            if process:
                processes.append(process)
                time.sleep(2)
        
        if not processes:
            print("\n[ERROR] No services started!")
            sys.exit(1)
        
        print("\n" + "=" * 60)
        print("[SUCCESS] ALL SERVICES STARTED")
        print("=" * 60)
        print(f"[INFO] Started {len(processes)} services")
        print("[INFO] API Gateway available at http://localhost:5000")
        print("\n[TEST] Test accounts:")
        print("   Admin: admin / admin123")
        print("   Editor: editor / editor123")
        print("   User: user / user123")
        print("\n[INFO] Press Ctrl+C to stop all services")
        print("=" * 60)
        
        for process in processes:
            try:
                process.wait()
            except:
                pass
            
    except KeyboardInterrupt:
        stop_services(processes)
        print("\n[SUCCESS] All services stopped")
    except Exception as e:
        print(f"\n[ERROR] {e}")
        stop_services(processes)
        sys.exit(1)