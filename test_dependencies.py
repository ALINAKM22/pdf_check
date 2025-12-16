#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тестовый скрипт для проверки зависимостей."""

print("Проверка зависимостей...\n")

# Проверка pandas
try:
    import pandas as pd
    print("✓ pandas установлен")
except ImportError as e:
    print(f"✗ pandas НЕ установлен: {e}")
    print("  Установите: pip install pandas")

# Проверка weasyprint
try:
    from weasyprint import HTML, CSS
    from weasyprint.text.fonts import FontConfiguration
    print("✓ weasyprint установлен")
    
    # Попытка создать простой PDF
    try:
        html = HTML(string="<html><body><h1>Тест</h1></body></html>")
        print("✓ weasyprint работает корректно")
    except Exception as e:
        print(f"⚠ weasyprint установлен, но есть проблемы: {e}")
        print("  На Windows может потребоваться GTK+ runtime")
        
except ImportError as e:
    print(f"✗ weasyprint НЕ установлен: {e}")
    print("  Установите: pip install weasyprint")
    print("  На Windows может потребоваться GTK+ runtime:")
    print("  https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer/releases")

# Проверка стандартных библиотек
import sys
print(f"\nPython версия: {sys.version}")
print(f"Платформа: {sys.platform}")


