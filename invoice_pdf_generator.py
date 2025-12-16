#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для генерации PDF-чеков из CSV/JSON данных с использованием HTML-шаблонов.
"""

import os
import json
import csv
import sys
import base64
import mimetypes
from pathlib import Path
from typing import List, Dict, Any, Optional
import pandas as pd
from weasyprint import HTML, CSS
from weasyprint.text.fonts import FontConfiguration


class InvoicePDFGenerator:
    """Класс для генерации PDF-чеков из данных."""
    
    def __init__(self, data_dir: str = "data", templates_dir: str = "templates", output_dir: str = "output"):
        """
        Инициализация генератора.
        
        Args:
            data_dir: Директория с файлами данных (CSV/JSON)
            templates_dir: Директория с HTML-шаблонами
            output_dir: Директория для сохранения PDF
        """
        self.data_dir = Path(data_dir)
        self.templates_dir = Path(templates_dir)
        self.output_dir = Path(output_dir)
        
        # Создаем директории, если их нет
        self.data_dir.mkdir(exist_ok=True)
        self.templates_dir.mkdir(exist_ok=True)
        self.output_dir.mkdir(exist_ok=True)
        
        # Настройка шрифта для поддержки кириллицы
        # WeasyPrint по умолчанию использует DejaVu Sans, который поддерживает кириллицу
        self.font_config = FontConfiguration()
        self.css = CSS(string='''
            * {
                font-family: 'DejaVu Sans', Arial, sans-serif;
            }
        ''', font_config=self.font_config)
    
    def get_data_files(self) -> List[Path]:
        """Получить список всех CSV и JSON файлов в директории данных."""
        files = []
        for ext in ['*.csv', '*.json']:
            files.extend(self.data_dir.glob(ext))
        return sorted(files)
    
    def get_template_files(self) -> List[Path]:
        """Получить список всех HTML-шаблонов."""
        files = list(self.templates_dir.glob('*.html'))
        return sorted(files)
    
    def read_csv_data(self, file_path: Path) -> List[Dict[str, Any]]:
        """Читать данные из CSV файла."""
        try:
            df = pd.read_csv(file_path, encoding='utf-8')
            return df.to_dict('records')
        except Exception as e:
            print(f"Ошибка при чтении CSV: {e}")
            # Попробуем стандартную библиотеку csv
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    return list(reader)
            except Exception as e2:
                print(f"Ошибка при чтении CSV через csv: {e2}")
                return []
    
    def read_json_data(self, file_path: Path) -> List[Dict[str, Any]]:
        """Читать данные из JSON файла."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                # Если это список, возвращаем как есть
                if isinstance(data, list):
                    return data
                # Если это словарь, пытаемся найти список внутри
                elif isinstance(data, dict):
                    # Ищем ключи, которые могут содержать список
                    for key in ['invoices', 'data', 'items', 'records']:
                        if key in data and isinstance(data[key], list):
                            return data[key]
                    # Если не нашли, возвращаем как список с одним элементом
                    return [data]
                return []
        except Exception as e:
            print(f"Ошибка при чтении JSON: {e}")
            return []
    
    def read_data_file(self, file_path: Path) -> List[Dict[str, Any]]:
        """Читать данные из файла (CSV или JSON)."""
        if file_path.suffix.lower() == '.csv':
            return self.read_csv_data(file_path)
        elif file_path.suffix.lower() == '.json':
            return self.read_json_data(file_path)
        else:
            return []
    
    def get_invoice_ids(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Извлечь список invoice id из данных."""
        invoices = []
        seen_ids = set()
        
        for record in data:
            # Ищем поле с invoice id (различные варианты названий)
            invoice_id = None
            for key in ['invoice_id', 'invoiceId', 'invoice', 'id', 'invoice_number', 'invoiceNumber']:
                if key in record and record[key] is not None:
                    invoice_id = str(record[key])
                    break
            
            if invoice_id and invoice_id not in seen_ids:
                seen_ids.add(invoice_id)
                invoices.append({
                    'id': invoice_id,
                    'data': record
                })
        
        return invoices
    
    def read_template(self, template_path: Path) -> str:
        """Читать HTML-шаблон."""
        try:
            with open(template_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            print(f"Ошибка при чтении шаблона: {e}")
            return ""
    
    def render_template(self, template: str, data: Dict[str, Any]) -> str:
        """Подставить данные в шаблон."""
        import re
        html = template
        
        # Находим все плейсхолдеры в шаблоне (формат {{key}})
        placeholders = re.findall(r'\{\{(\w+)\}\}', html)

        # Встраиваем логотип как data URI, чтобы исключить проблемы с путями
        logo_extensions = ['png', 'jpg', 'jpeg']
        logo_path: Optional[Path] = None

        for ext in logo_extensions:
            candidate = self.templates_dir / f"logo.{ext}"
            if candidate.exists():
                logo_path = candidate
                break

        if logo_path and logo_path.exists():
            try:
                mime_type, _ = mimetypes.guess_type(str(logo_path))
                # По умолчанию считаем PNG
                if not mime_type:
                    mime_type = "image/png"
                with open(logo_path, "rb") as f:
                    encoded = base64.b64encode(f.read()).decode("ascii")
                data_uri = f"data:{mime_type};base64,{encoded}"
                # Заменяем src="logo.png"/"logo.jpg"/"logo.jpeg" на встроенный data URI
                html = re.sub(
                    r'src="logo\.(png|jpg|jpeg)"',
                    f'src="{data_uri}"',
                    html,
                    flags=re.IGNORECASE,
                )
            except Exception as e:
                print(f"⚠ Не удалось встроить логотип: {e}")
                # Если не смогли встроить, просто скрываем контейнер логотипа
                html = re.sub(r'<div class="logo-container"[^>]*>.*?</div>\s*', '', html, flags=re.DOTALL)
        else:
            # Если логотип не найден, скрываем контейнер
            html = re.sub(r'<div class="logo-container"[^>]*>.*?</div>\s*', '', html, flags=re.DOTALL)

        # Заменяем все найденные плейсхолдеры
        for key in placeholders:
            placeholder = f"{{{{{key}}}}}"
            # Берем значение из данных, если есть, иначе пустая строка
            value = data.get(key)
            if value is None or value == "":
                replacement = ""
            else:
                replacement = str(value)
            html = html.replace(placeholder, replacement)
        
        # Удаляем оставшиеся плейсхолдеры (на случай если что-то пропустили)
        html = re.sub(r'\{\{[^}]+\}\}', '', html)
        
        # Удаляем строки с пустыми значениями после замены
        # Ищем строки вида <p><strong>Текст:</strong> </p> где после </strong> только пробелы/пустота до </p>
        # Это обрабатывает случаи когда поле отсутствует в данных
        # Паттерн: <p><strong>любой текст</strong> пробелы </p>
        html = re.sub(r'<p><strong>[^<]*</strong>\s*</p>', '', html, flags=re.MULTILINE)
        
        return html
    
    def generate_pdf(self, html_content: str, output_path: Path):
        """Генерировать PDF из HTML."""
        try:
            # Устанавливаем base_url для корректной обработки относительных путей к изображениям.
            # Используем абсолютный путь, так как Path.as_uri() не работает с относительными путями.
            base_url = self.templates_dir.resolve().as_uri()
            HTML(
                string=html_content,
                base_url=base_url,
            ).write_pdf(
                output_path,
                stylesheets=[self.css],
                font_config=self.font_config,
            )
            print(f"✓ PDF успешно создан: {output_path}")
        except Exception as e:
            print(f"✗ Ошибка при генерации PDF: {e}")
            raise
    
    def open_pdf(self, pdf_path: Path):
        """Открыть PDF в системной программе."""
        try:
            if sys.platform == 'win32':
                os.startfile(str(pdf_path))
            elif sys.platform == 'darwin':  # macOS
                os.system(f'open "{pdf_path}"')
            else:  # Linux
                os.system(f'xdg-open "{pdf_path}"')
        except Exception as e:
            print(f"Не удалось открыть PDF автоматически: {e}")
            print(f"PDF сохранен по пути: {pdf_path}")
    
    def display_menu(self, title: str, items: List[Any], item_name: str = "элемент") -> Optional[int]:
        """Отобразить меню выбора и вернуть выбранный индекс."""
        if not items:
            print(f"\n⚠ Нет доступных {item_name}ов.")
            return None
        
        print(f"\n{'='*60}")
        print(f"  {title}")
        print(f"{'='*60}")
        for i, item in enumerate(items, 1):
            if isinstance(item, Path):
                print(f"  {i}. {item.name}")
            else:
                print(f"  {i}. {item}")
        print(f"{'='*60}")
        
        while True:
            try:
                choice = input(f"\nВыберите {item_name} (1-{len(items)}): ").strip()
                index = int(choice) - 1
                if 0 <= index < len(items):
                    return index
                else:
                    print(f"⚠ Пожалуйста, введите число от 1 до {len(items)}")
            except ValueError:
                print("⚠ Пожалуйста, введите корректное число")
            except KeyboardInterrupt:
                print("\n\nОперация отменена.")
                return None
    
    def run(self):
        """Основной цикл работы программы."""
        print("\n" + "="*60)
        print("  ГЕНЕРАТОР PDF-ЧЕКОВ")
        print("="*60)
        
        # Получаем списки файлов
        data_files = self.get_data_files()
        template_files = self.get_template_files()
        
        # Показываем доступные файлы
        print("\n📁 Доступные файлы с данными:")
        if data_files:
            for i, file in enumerate(data_files, 1):
                print(f"   {i}. {file.name}")
        else:
            print("   (нет файлов)")
        
        print("\n📄 Доступные HTML-шаблоны:")
        if template_files:
            for i, template in enumerate(template_files, 1):
                print(f"   {i}. {template.name}")
        else:
            print("   (нет шаблонов)")
        
        if not data_files or not template_files:
            print("\n⚠ Для работы программы необходимы файлы данных и шаблоны.")
            print(f"   Поместите CSV/JSON файлы в: {self.data_dir}")
            print(f"   Поместите HTML-шаблоны в: {self.templates_dir}")
            return
        
        # Выбор файла данных
        data_index = self.display_menu("ВЫБОР ФАЙЛА ДАННЫХ", data_files, "файл")
        if data_index is None:
            return
        
        selected_data_file = data_files[data_index]
        print(f"\n✓ Выбран файл данных: {selected_data_file.name}")
        
        # Выбор шаблона
        template_index = self.display_menu("ВЫБОР HTML-ШАБЛОНА", template_files, "шаблон")
        if template_index is None:
            return
        
        selected_template = template_files[template_index]
        print(f"\n✓ Выбран шаблон: {selected_template.name}")
        
        # Читаем данные
        print(f"\n📖 Чтение данных из {selected_data_file.name}...")
        data = self.read_data_file(selected_data_file)
        
        if not data:
            print("⚠ Не удалось прочитать данные или файл пуст.")
            return
        
        # Получаем список invoice id
        print(f"📋 Поиск чеков в данных...")
        invoices = self.get_invoice_ids(data)
        
        if not invoices:
            print("⚠ Не найдено ни одного чека (invoice id) в данных.")
            print("   Убедитесь, что в данных есть поле: invoice_id, invoiceId, invoice, id, invoice_number или invoiceNumber")
            return
        
        # Выбор invoice id
        invoice_list = [f"Invoice ID: {inv['id']}" for inv in invoices]
        invoice_index = self.display_menu("ВЫБОР ЧЕКА", invoice_list, "чек")
        if invoice_index is None:
            return
        
        selected_invoice = invoices[invoice_index]
        print(f"\n✓ Выбран чек: {selected_invoice['id']}")
        
        # Читаем шаблон
        print(f"\n📄 Чтение шаблона {selected_template.name}...")
        template = self.read_template(selected_template)
        
        if not template:
            print("⚠ Не удалось прочитать шаблон.")
            return
        
        # Генерируем HTML
        print("🔧 Подстановка данных в шаблон...")
        html_content = self.render_template(template, selected_invoice['data'])
        
        # Генерируем PDF
        output_filename = f"invoice_{selected_invoice['id']}.pdf"
        output_path = self.output_dir / output_filename
        
        print(f"\n📝 Генерация PDF...")
        try:
            self.generate_pdf(html_content, output_path)
            
            # Открываем PDF
            print(f"🔓 Открытие PDF...")
            self.open_pdf(output_path)
            
            print(f"\n{'='*60}")
            print("  ✓ ГОТОВО!")
            print(f"{'='*60}\n")
            
        except Exception as e:
            print(f"\n✗ Ошибка при генерации PDF: {e}")


def main():
    """Точка входа в программу."""
    # Проверка зависимостей перед запуском
    try:
        import pandas as pd
    except ImportError:
        print("✗ Ошибка: библиотека pandas не установлена.")
        print("  Установите зависимости: pip install -r requirements.txt")
        return
    
    try:
        from weasyprint import HTML, CSS
    except ImportError:
        print("✗ Ошибка: библиотека weasyprint не установлена.")
        print("  Установите зависимости: pip install -r requirements.txt")
        print("  На Windows может потребоваться установка GTK+ runtime:")
        print("  https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer/releases")
        return
    except Exception as e:
        print(f"✗ Ошибка при импорте weasyprint: {e}")
        print("  На Windows может потребоваться установка GTK+ runtime")
        return
    
    try:
        generator = InvoicePDFGenerator()
        generator.run()
    except KeyboardInterrupt:
        print("\n\nПрограмма прервана пользователем.")
    except Exception as e:
        print(f"\n✗ Критическая ошибка: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

