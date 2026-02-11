from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from urllib.parse import quote
import time
import re


class YandexParser:
    def __init__(self, driver=None, headless=True):
        """Парсер Яндекс.Маркет - ищет одну ссылку"""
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

        # Опции для обхода блокировок
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        options.add_argument(
            'user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

        # Оптимизации
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')

        try:
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=options)

            # Обход детекции
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

            # Таймауты
            self.driver.set_page_load_timeout(20)
            self.driver.implicitly_wait(2)

        except Exception as e:
            print(f"[YANDEX] Ошибка драйвера: {e}")
            raise

    def price(self):
        price_price = self.driver.find_elements(By.CSS_SELECTOR, ".ds-text_headline-3_tight")
        for price in price_price:
            if price:
                return price.text

    def name(self):
        name_name = self.driver.find_elements(By.CLASS_NAME, "ds-text_withHyphens")
        for name in name_name:
            if name:
                return name.text

    def check_words_in_query(self, element_text, query):
        """Проверяет, что все слова из элемента есть в запросе"""
        if not element_text or not query:
            return False
        element_lower = element_text.lower().strip()
        query_lower = query.lower().strip()

        element_words = [w for w in re.findall(r'\b\w+\b', element_lower) if len(w) > 1]

        if not element_words:
            return False

        for word in element_words:
            if not re.search(r'\b' + re.escape(word) + r'\b', query_lower):
                return False

        return True

    def get_containers(self):
        """Получение всех контейнеров с фильтрами"""
        containers = []
        css_selectors = [
            "div[data-zone-name='filter']",  # Основной селектор фильтров
        ]

        for css_select in css_selectors:
            try:
                found = self.driver.find_elements(By.CSS_SELECTOR, css_select)
                if found:
                    containers.extend(found)
            except Exception:
                continue

        # Убираем дубликаты
        unique_containers = []
        seen = set()
        for container in containers:
            if container not in seen:
                seen.add(container)
                unique_containers.append(container)

        return unique_containers

    def scroll_to_element(self, element):
        """Прокручивает страницу к элементу"""
        try:
            self.driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center', behavior: 'smooth'});",
                element
            )
            time.sleep(0.3)
        except:
            pass

    def get_filter_elements(self, container):
        """Получение всех элементов фильтров из контейнера"""
        filter_elements = []
        selectors = [
            "label",  # Метки чекбоксов
            "span",  # Текстовые элементы
            "div[data-auto='filter-item']",  # Элементы фильтров
            "a[data-auto='filter-link']",  # Ссылки фильтров
            "input[type='checkbox'] + span",  # Текст рядом с чекбоксом
            "input[type='radio'] + span",  # Текст рядом с радиокнопкой
        ]

        for selector in selectors:
            try:
                elements = container.find_elements(By.CSS_SELECTOR, selector)
                for element in elements:
                    try:
                        text = element.text.strip()
                        if text and len(text) > 1 and len(text) < 100:
                            # Исключаем технические тексты
                            if not any(word in text.lower() for word in ['₽', 'рубль', 'цена', 'оплата', 'доставка']):
                                filter_elements.append({
                                    'element': element,
                                    'text': text
                                })
                    except:
                        continue
            except:
                continue

        # Убираем дубликаты по тексту
        unique_elements = []
        seen_texts = set()
        for item in filter_elements:
            if item['text'] not in seen_texts:
                seen_texts.add(item['text'])
                unique_elements.append(item)

        return unique_elements

    def process_containers(self, query):
        """Обработка всех контейнеров и применение подходящих фильтров"""
        containers = self.get_containers()

        for container_index, container in enumerate(containers, 1):
            try:
                # Получаем все элементы фильтров в этом контейнере
                filter_elements = self.get_filter_elements(container)

                if not filter_elements:
                    continue

                # Ищем самый подходящий фильтр
                best_element = None
                best_score = 0

                for item in filter_elements:
                    element_text = item['text']
                    element = item['element']

                    if self.check_words_in_query(element_text, query):
                        score = len(element_text.split())
                        if score > best_score:
                            best_score = score
                            best_element = element

                # Применяем лучший фильтр, если нашли
                if best_element:
                    try:
                        self.scroll_to_element(best_element)
                        best_element.click()
                        time.sleep(1)
                    except:
                        try:
                            self.driver.execute_script("arguments[0].click();", best_element)
                            time.sleep(1)
                        except:
                            pass

            except Exception:
                continue

    def find_single_link(self):
        """Ищет ОДНУ ссылку с параметром from-show-uid (оригинальная логика)"""
        try:
            check = "from-show-uid"
            find_links = self.driver.find_elements(By.CSS_SELECTOR, "a.EQlfk")

            for link in find_links:
                try:
                    url = link.get_attribute("href")
                    if url and check in url:
                        print(f"[YANDEX] Найдена ссылка: {url}")
                        return url
                except Exception:
                    continue

            return None

        except Exception as e:
            print(f"[YANDEX] Ошибка поиска ссылки: {e}")
            return None

    def process_query(self, query):
        """Основной метод обработки запроса для Яндекс.Маркет - ищет ОДНУ ссылку"""
        print(f"[YANDEX] Обрабатываю запрос: '{query}'")

        try:
            # Кодируем запрос для URL
            encoded_query = quote(query, safe="")
            url = f'https://market.yandex.ru/search?text={encoded_query}&how=aprice'

            print(f"[YANDEX] Загружаю страницу: {url[:80]}...")
            self.driver.get(url)
            time.sleep(3)

            # Проверяем загрузку
            if "yandex" in self.driver.current_url.lower():
                print("[YANDEX] Страница загружена, начинаю обработку фильтров")

                # Обрабатываем фильтры (оригинальная логика)
                self.process_containers(query)
                time.sleep(2)

                # Ищем одну ссылку (оригинальная логика)
                product_url = self.find_single_link()
                # Переходим на страницу товара чтобы достать имя и прайс
                self.driver.get(product_url)
                # Достаём имя
                name = self.name()
                # Достаём прайс
                price = self.price()


                if product_url:
                    # Формируем минимальный результат
                    return {
                        'name': name,
                        'link': product_url,
                        'price': price,  # Яндекс не показывает цену на этой странице
                        'article': ''
                    }
                else:
                    print("[YANDEX] Ссылка не найдена")
                    return None
            else:
                print("[YANDEX] Не удалось загрузить Яндекс.Маркет")
                return None

        except Exception as e:
            print(f"[YANDEX] Ошибка обработки запроса: {e}")
            return None

    def close(self):
        """Закрытие драйвера"""
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass


# def main():
#     yandex_parser = YandexParser(headless=False)
#     yandex_parser.process_query("корм для кошел sheba")
#
# if __name__ == "__main__":
#     main()