import subprocess
import os
import sys
import time

def run_service(script_path, port):
    """Запуск сервиса в отдельном процессе"""
    python_path = sys.executable
    full_path = os.path.join(os.path.dirname(__file__), script_path)
    
    if not os.path.exists(full_path):
        print(f"ОШИБКА: Файл {full_path} не найден!")
        return None
    
    print(f"Запуск {script_path} на порту {port}")
    process = subprocess.Popen(
        [python_path, full_path],
        cwd=os.path.dirname(full_path)
    )
    return process

if __name__ == '__main__':
    current_dir = os.path.dirname(__file__)
    print(f"Текущая директория: {current_dir}")
    
    services = [
        ('auth-service/app.py', 5001),
        ('preferences-service/app.py', 5002),
        ('news-service/app.py', 5003),
        ('feed-service/app.py', 5004),
        ('history-service/app.py', 5005),
        ('comments-service/app.py', 5006), 
        ('app.py', 5000),  # API Gateway в корне
    ]
    
    processes = []
    
    try:
        print("Запуск микросервисов...")
        for service_path, port in services:
            process = run_service(service_path, port)
            if process:
                processes.append(process)
                time.sleep(2)
        
        if not processes:
            print("Не удалось запустить ни один сервис!")
            sys.exit(1)
        
        print(f"\nЗапущено {len(processes)} сервисов")
        print("API Gateway доступен на http://localhost:5000")
        print("Нажмите Ctrl+C для остановки всех сервисов")
        
        for process in processes:
            process.wait()
            
    except KeyboardInterrupt:
        print("\nОстановка всех сервисов...")
        for process in processes:
            process.terminate()