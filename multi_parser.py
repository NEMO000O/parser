"""
Мультипарсер для одновременного поиска на всех маркетплейсах
"""
import threading
import time
from parser.simple_ozon_parser import SimpleOzonParser  # НОВЫЙ импорт
from parser.yandex_parser import YandexParser
from parser.wildberries_parser import WildberriesParser


class MultiParser:
    """Класс для одновременного парсинга всех маркетплейсов"""

    def __init__(self):
        pass

    def extract_price_value(self, price_str):
        """Извлекает числовое значение цены из строки"""
        if not price_str or 'Цена не указана' in price_str:
            return float('inf')

        try:
            # Удаляем все символы кроме цифр
            cleaned = ''.join(filter(str.isdigit, price_str))
            if cleaned:
                return float(cleaned)
            return float('inf')
        except:
            return float('inf')

    def process_query(self, query, session_id):
        """Основной метод - запуск всех парсеров"""
        print(f"[MULTI][SESSION {session_id}] Запускаю поиск на всех маркетплейсах: '{query}'")

        # Создаем ЛОКАЛЬНЫЕ переменные для этой сессии
        results = {}
        completed = {
            'ozon': False,
            'yandex': False,
            'wildberries': False
        }

        # Увеличенные таймауты
        timeouts = {
            'ozon': 90,      # Уменьшили для простого парсера
            'yandex': 120,
            'wildberries': 90
        }

        # Функции для запуска в потоках
        def run_ozon():
            print(f"[MULTI][SESSION {session_id}] Запускаю УПРОЩЕННЫЙ Ozon парсер...")
            try:
                ozon_parser = SimpleOzonParser(headless=True)
                result = ozon_parser.process_query(query)

                if result:
                    results['ozon'] = {
                        'marketplace': 'ozon',
                        'product': {
                            'product_name': result.get('name', f'Товар по запросу "{query}"'),
                            'product_url': result.get('link', ''),
                            'display_price': result.get('price', 'Цена не указана'),
                            'product_id': result.get('article', '')
                        },
                        'price': self.extract_price_value(result.get('price', '')),
                        'success': True
                    }
                    print(f"[MULTI][SESSION {session_id}] Ozon: найден товар за {result.get('price')}")
                else:
                    results['ozon'] = {
                        'marketplace': 'ozon',
                        'error': 'Товары не найдены',
                        'success': False
                    }
                    print(f"[MULTI][SESSION {session_id}] Ozon: товары не найдены")
            except Exception as e:
                print(f"[MULTI][SESSION {session_id}] Ошибка Ozon парсера: {e}")
                import traceback
                traceback.print_exc()
                results['ozon'] = {
                    'marketplace': 'ozon',
                    'error': f'Ошибка: {str(e)[:50]}',
                    'success': False
                }
            finally:
                completed['ozon'] = True
                print(f"[MULTI][SESSION {session_id}] Ozon парсер завершен")
                try:
                    ozon_parser.close()
                except:
                    pass

        def run_yandex():
            print(f"[MULTI][SESSION {session_id}] Запускаю Яндекс.Маркет парсер...")
            try:
                yandex_parser = YandexParser(headless=True)
                result = yandex_parser.process_query(query)

                if result:
                    results['yandex'] = {
                        'marketplace': 'yandex',
                        'product': {
                            'product_name': result.get('name', f'Товар по запросу "{query}"'),
                            'product_url': result.get('link', ''),
                            'display_price': result.get('price', 'Цена не указана'),
                            'product_id': result.get('article', '')
                        },
                        'price': self.extract_price_value(result.get('price', '')),
                        'success': True
                    }
                    print(f"[MULTI][SESSION {session_id}] Яндекс.Маркет: найдена ссылка: {result.get('link', '')[:80]}...")
                else:
                    results['yandex'] = {
                        'marketplace': 'yandex',
                        'error': 'Ссылка не найдена',
                        'success': False
                    }
                    print(f"[MULTI][SESSION {session_id}] Яндекс.Маркет: ссылка не найдена")
            except Exception as e:
                print(f"[MULTI][SESSION {session_id}] Ошибка Яндекс.Маркет парсера: {e}")
                import traceback
                traceback.print_exc()
                results['yandex'] = {
                    'marketplace': 'yandex',
                    'error': f'Ошибка: {str(e)[:50]}',
                    'success': False
                }
            finally:
                completed['yandex'] = True
                print(f"[MULTI][SESSION {session_id}] Яндекс.Маркет парсер завершен")
                try:
                    yandex_parser.close()
                except:
                    pass

        def run_wildberries():
            print(f"[MULTI][SESSION {session_id}] Запускаю Wildberries парсер...")
            try:
                wb_parser = WildberriesParser(headless=True)
                result = wb_parser.process_query(query)

                if result:
                    results['wildberries'] = {
                        'marketplace': 'wildberries',
                        'product': {
                            'product_name': result.get('name', 'Без названия'),
                            'product_url': result.get('link', ''),
                            'display_price': result.get('price', 'Цена не указана'),
                            'product_id': result.get('article', '')
                        },
                        'price': self.extract_price_value(result.get('price', '')),
                        'success': True
                    }
                    print(f"[MULTI][SESSION {session_id}] Wildberries: найден товар за {result.get('price')}")
                else:
                    results['wildberries'] = {
                        'marketplace': 'wildberries',
                        'error': 'Товары не найдены',
                        'success': False
                    }
                    print(f"[MULTI][SESSION {session_id}] Wildberries: товары не найдены")
            except Exception as e:
                print(f"[MULTI][SESSION {session_id}] Ошибка Wildberries парсера: {e}")
                import traceback
                traceback.print_exc()
                results['wildberries'] = {
                    'marketplace': 'wildberries',
                    'error': f'Ошибка: {str(e)[:50]}',
                    'success': False
                }
            finally:
                completed['wildberries'] = True
                print(f"[MULTI][SESSION {session_id}] Wildberries парсер завершен")
                try:
                    wb_parser.close()
                except:
                    pass

        # Создаем и запускаем потоки
        threads = []

        ozon_thread = threading.Thread(target=run_ozon)
        threads.append(ozon_thread)

        yandex_thread = threading.Thread(target=run_yandex)
        threads.append(yandex_thread)

        wb_thread = threading.Thread(target=run_wildberries)
        threads.append(wb_thread)

        # Запускаем все потоки
        for thread in threads:
            thread.start()

        # Ждем завершения с таймаутами
        print(f"[MULTI][SESSION {session_id}] Ожидаю завершения всех парсеров...")

        ozon_thread.join(timeout=timeouts['ozon'])
        if ozon_thread.is_alive():
            print(f"[MULTI][SESSION {session_id}] ⚠️  Таймаут для Ozon ({timeouts['ozon']} сек)")
            if 'ozon' not in results:
                results['ozon'] = {
                    'marketplace': 'ozon',
                    'error': f'Таймаут ({timeouts["ozon"]} сек)',
                    'success': False
                }
            completed['ozon'] = True

        yandex_thread.join(timeout=timeouts['yandex'])
        if yandex_thread.is_alive():
            print(f"[MULTI][SESSION {session_id}] ⚠️  Таймаут для Яндекс.Маркет ({timeouts['yandex']} сек)")
            if 'yandex' not in results:
                results['yandex'] = {
                    'marketplace': 'yandex',
                    'error': f'Таймаут ({timeouts["yandex"]} сек)',
                    'success': False
                }
            completed['yandex'] = True

        wb_thread.join(timeout=timeouts['wildberries'])
        if wb_thread.is_alive():
            print(f"[MULTI][SESSION {session_id}] ⚠️  Таймаут для Wildberries ({timeouts['wildberries']} сек)")
            if 'wildberries' not in results:
                results['wildberries'] = {
                    'marketplace': 'wildberries',
                    'error': f'Таймаут ({timeouts["wildberries"]} сек)',
                    'success': False
                }
            completed['wildberries'] = True

        # Проверяем завершение
        for marketplace in ['ozon', 'yandex', 'wildberries']:
            if not completed[marketplace]:
                if marketplace not in results:
                    results[marketplace] = {
                        'marketplace': marketplace,
                        'error': 'Не завершился вовремя',
                        'success': False
                    }
                completed[marketplace] = True

        # Статистика
        successful = sum(1 for r in results.values() if r.get('success', False))
        print(f"[MULTI][SESSION {session_id}] Поиск завершен. Успешно: {successful}/{len(results)}")

        return results