from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
import time
import re
from urllib.parse import quote


class WildberriesParser:
    def __init__(self, driver=None, headless=True):
        """Упрощенный парсер Wildberries"""
        self.driver = driver
        self.headless = headless
        if not self.driver:
            self.setup_driver()

    def setup_driver(self):
        """Настройка драйвера"""
        options = webdriver.ChromeOptions()

        if self.headless:
            options.add_argument('--headless=new')
            options.add_argument('--window-size=1920,1080')
        else:
            options.add_argument('--start-maximized')

        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        options.add_argument(
            'user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')

        try:
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            self.driver.set_page_load_timeout(20)
            self.driver.implicitly_wait(2)
        except Exception as e:
            print(f"[WILDBERRIES] Ошибка драйвера: {e}")
            raise

    def search(self, query):
        """Поиск товаров"""
        try:
            encoded_query = quote(query, safe='')
            url = f"https://www.wildberries.ru/catalog/0/search.aspx?search={encoded_query}&sort=popular"
            self.driver.get(url)
            time.sleep(3)
            return True
        except Exception as e:
            print(f"[WILDBERRIES] Ошибка поиска: {e}")
            return False

    def get_product_info_simple(self):
        """Простой метод получения информации о товарах"""
        products = []

        try:
            # Прокручиваем для загрузки
            self.driver.execute_script("window.scrollTo(0, 500);")
            time.sleep(2)

            # Ищем карточки товаров
            cards = self.driver.find_elements(By.CSS_SELECTOR, "article.product-card, div.product-card")

            for i, card in enumerate(cards[:40], 1):  # Берем первые 10 товаров
                try:
                    # Получаем весь текст карточки
                    card_text = card.text.strip()

                    if not card_text:
                        continue

                    # Разбиваем на строки
                    lines = [line.strip() for line in card_text.split('\n') if line.strip()]

                    # Фильтруем строки - удаляем служебную информацию
                    clean_lines = []
                    for line in lines:
                        line_lower = line.lower()
                        # ИСКЛЮЧАЕМ служебные строки
                        if any(bad_word in line_lower for bad_word in [
                            'хорошая цена', 'good price',
                            'за отзыв', 'бонус за отзыв',
                            'написать отзыв', 'оставить отзыв',
                            'оценить', 'вопрос', 'шт', 'кг', 'г',
                            'размер', 'цвет', 'артикул',
                            'купить', 'в корзину', ' с WB Кошельком'
                        ]):
                            continue
                        if len(line) > 2:  # Удаляем слишком короткие строки
                            clean_lines.append(line)

                    if len(clean_lines) < 2:
                        continue

                    # НАЗВАНИЕ - обычно самая длинная строка без цены
                    name = clean_lines[0]  # Первая неслужебная строка
                    for line in clean_lines:
                        if '₽' not in line and len(line) > len(name):
                            name = line

                    # ЦЕНА - ищем строку с ₽
                    price = "Цена не указана"
                    for line in clean_lines:
                        if '₽' in line:
                            # Берем первую цену в строке
                            price_match = re.search(r'(\d[\d\s]*)\s*₽', line)
                            if price_match:
                                price_value = price_match.group(1).replace(' ', '').replace('\xa0', '')
                                price = f"{int(price_value):,}".replace(',', ' ') + ' ₽'
                                break

                    # ССЫЛКА
                    link = ""
                    try:
                        link_elem = card.find_element(By.CSS_SELECTOR, "a[href*='/catalog/']")
                        href = link_elem.get_attribute('href')
                        if href:
                            link = href if href.startswith('http') else f"https://www.wildberries.ru{href}"
                    except:
                        pass

                    # АРТИКУЛ из ссылки
                    article = ""
                    if link:
                        match = re.search(r'/(\d{6,})/', link)
                        if match:
                            article = match.group(1)

                    products.append({
                        "marketplace": "wildberries",
                        "name": name[:100],
                        "price": price,
                        "link": link,
                        "article": article,
                        "index": i
                    })

                except Exception as e:
                    print(f"[WILDBERRIES] Ошибка обработки товара {i}: {e}")
                    continue

        except Exception as e:
            print(f"[WILDBERRIES] Ошибка сбора товаров: {e}")

        return products

    def find_cheapest_product(self, products):
        """Находит самый дешевый товар"""
        if not products:
            return None

        cheapest = None
        cheapest_price = float('inf')

        for product in products:
            try:
                price_str = product['price']
                if price_str and 'Цена не указана' not in price_str:
                    # Извлекаем цифры из цены
                    digits = ''.join(filter(str.isdigit, price_str))
                    if digits:
                        price = int(digits)
                        if price < cheapest_price:
                            cheapest_price = price
                            cheapest = product
            except:
                continue

        return cheapest

    def process_query(self, query):
        """Основной метод обработки запроса"""
        print(f"[WILDBERRIES] Обрабатываю запрос: '{query}'")

        try:
            # Поиск
            if not self.search(query):
                return None

            # Сбор товаров
            products = self.get_product_info_simple()
            print(f"[WILDBERRIES] Собрано {len(products)} товаров")

            # Находим самый дешевый
            cheapest = self.find_cheapest_product(products)

            if cheapest:
                print(f"[WILDBERRIES] Найден самый дешевый товар: {cheapest['price']}")
                return cheapest
            else:
                return None

        except Exception as e:
            print(f"[WILDBERRIES] Ошибка: {e}")
            return None

    def close(self):
        """Закрытие драйвера"""
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass