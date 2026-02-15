import time
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
import random


class SimpleOzonParser:
    def __init__(self, headless=True):
        self.headless = headless
        self.driver = None

    def setup_driver(self):
        options = webdriver.ChromeOptions()

        if self.headless:
            options.add_argument('--headless=new')
        options.add_argument('--window-size=1920,1080')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')

        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)

        user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
            'Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1'
        ]
        options.add_argument(f'user-agent={random.choice(user_agents)}')

        options.add_argument('--disable-gpu')
        options.add_argument('--disable-extensions')
        options.add_argument('--disable-popup-blocking')
        options.add_argument('--disable-notifications')
        options.add_argument('--lang=ru-RU,ru')

        try:
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=options)

            self.driver.set_page_load_timeout(20)
            self.driver.set_script_timeout(20)
            self.driver.implicitly_wait(3)

            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            self.driver.execute_script("window.navigator.chrome = {runtime: {}};")

            print(f"[OZON SIMPLE] Драйвер настроен (headless: {self.headless})")

        except Exception as e:
            print(f"[OZON SIMPLE] Ошибка драйвера: {e}")
            try:
                self.driver = webdriver.Chrome(options=options)
                self.driver.set_page_load_timeout(20)
                print("[OZON SIMPLE] Драйвер создан без Service")
            except Exception as e2:
                print(f"[OZON SIMPLE] Критическая ошибка: {e2}")
                raise

    def search_products(self, query):
        print(f"[OZON SIMPLE] Ищу: '{query}'")

        if not self.driver:
            self.setup_driver()

        try:
            url = f"https://m.ozon.ru/search/?text={query}"
            print(f"[OZON SIMPLE] Загружаю: {url}")

            self.driver.get(url)
            time.sleep(3 + random.uniform(1, 2))

            if "ozon" not in self.driver.current_url.lower():
                print("[OZON SIMPLE] Не удалось загрузить Ozon")
                return []

            self.scroll_page()
            products = self.extract_products()
            print(f"[OZON SIMPLE] Найдено товаров: {len(products)}")

            return products

        except TimeoutException:
            print("[OZON SIMPLE] Таймаут при загрузке")
            return []
        except Exception as e:
            print(f"[OZON SIMPLE] Ошибка поиска: {e}")
            return []

    def scroll_page(self):
        try:
            scroll_pause = 0.5
            last_height = self.driver.execute_script("return document.body.scrollHeight")

            for i in range(3):
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(scroll_pause + random.uniform(0.2, 0.5))

                new_height = self.driver.execute_script("return document.body.scrollHeight")
                if new_height == last_height:
                    break
                last_height = new_height

            self.driver.execute_script("window.scrollTo(0, 200);")
            time.sleep(1)

        except Exception as e:
            print(f"[OZON SIMPLE] Ошибка прокрутки: {e}")

    def extract_products(self):
        products = []

        try:
            product_selectors = [
                'a[href*="/product/"]',
                'div[data-widget="searchResultsV2"] a',
                'article a',
                'div[data-index] a'
            ]

            all_links = []
            for selector in product_selectors:
                try:
                    links = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if links:
                        print(f"[OZON SIMPLE] Нашел {len(links)} элементов по селектору: {selector}")
                        all_links.extend(links)
                except:
                    continue

            seen_urls = set()
            for link in all_links[:20]:
                try:
                    url = link.get_attribute('href')
                    if not url or 'product' not in url:
                        continue

                    if url.startswith('/'):
                        url = f'https://m.ozon.ru{url}'
                    elif not url.startswith('http'):
                        continue

                    if url in seen_urls:
                        continue
                    seen_urls.add(url)

                    try:
                        container = link.find_element(By.XPATH,
                                                      "./ancestor::div[contains(@class, 'widget') or contains(@class, 'tile') or contains(@class, 'item')][1]")

                        name = "Товар с Ozon"
                        try:
                            name_elem = container.find_element(By.CSS_SELECTOR,
                                                               'span.tsBody500Medium, div[data-widget="megaPaginator"] span, span[data-widget="itemTitle"]')
                            name = name_elem.text.strip()[:100]
                        except:
                            pass

                        price = "Цена не указана"
                        try:
                            price_elem = container.find_element(By.CSS_SELECTOR,
                                                                'span[data-widget="itemPrice"], span.tsHeadline500Medium, .price')
                            price_text = price_elem.text.strip()
                            if price_text and any(c.isdigit() for c in price_text):
                                price = price_text
                        except:
                            pass

                        price = re.sub(r'\s+', ' ', price).strip()

                        products.append({
                            'marketplace': 'ozon',
                            'name': name,
                            'price': price,
                            'link': url,
                            'article': self.extract_article_from_url(url)
                        })

                    except:
                        products.append({
                            'marketplace': 'ozon',
                            'name': f"Товар по запросу",
                            'price': "Цена не указана",
                            'link': url,
                            'article': self.extract_article_from_url(url)
                        })

                except Exception as e:
                    print(f"[OZON SIMPLE] Ошибка обработки товара: {e}")
                    continue

        except Exception as e:
            print(f"[OZON SIMPLE] Ошибка извлечения товаров: {e}")

        return products

    def extract_article_from_url(self, url):
        try:
            match = re.search(r'/product/(\d+)', url)
            if match:
                return match.group(1)
        except:
            pass
        return ""

    def find_cheapest(self, products):
        if not products:
            return None

        cheapest = None
        cheapest_price = float('inf')

        for product in products:
            try:
                price_str = product['price']
                if 'Цена не указана' not in price_str:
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
        print(f"[OZON SIMPLE] Обрабатываю запрос: '{query}'")

        try:
            products = self.search_products(query)

            if products:
                cheapest = self.find_cheapest(products)
                if cheapest:
                    print(f"[OZON SIMPLE] Найден самый дешевый товар: {cheapest['price']}")
                    return cheapest

            return None

        except Exception as e:
            print(f"[OZON SIMPLE] Ошибка обработки: {e}")
            return None

    def close(self):
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass