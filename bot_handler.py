"""
Обработчик Telegram бота без прогресс-сообщений
"""
import telebot
from telebot import types
import threading
from config import BOT_TOKEN, CHANNEL_USERNAME, MARKETPLACES
from session.session_manager import SessionManager
from parser.multi_parser import MultiParser  # Только импорт класса


class TelegramBotHandler:
    """Основной класс для обработки команд бота"""

    def __init__(self):
        self.bot = telebot.TeleBot(BOT_TOKEN)
        self.session_manager = SessionManager()
        # УБИРАЕМ общий multi_parser - создаем отдельный для каждого запроса
        self.setup_handlers()

    def setup_handlers(self):
        """Настройка обработчиков команд"""

        @self.bot.message_handler(commands=['start'])
        def start_command(message):
            self.handle_start(message)

        @self.bot.message_handler(func=lambda message: message.text == 'Я подписался :)')
        def subscribed_message(message):
            self.handle_start(message)

        @self.bot.message_handler(commands=['status'])
        def status_command(message):
            self.handle_status(message)

        @self.bot.message_handler(commands=['cancel'])
        def cancel_command(message):
            self.handle_cancel(message)

        @self.bot.message_handler(func=lambda message: True)
        def handle_message(message):
            self.handle_product_query(message)

    def check_subscription(self, user_id):
        """Проверка подписки на канал"""
        try:
            member = self.bot.get_chat_member(
                chat_id=CHANNEL_USERNAME,
                user_id=user_id
            )
            return member.status in ['member', 'administrator', 'creator']
        except Exception as e:
            print(f"[BOT] Ошибка проверки подписки: {e}")
            return True

    def handle_start(self, message):
        """Обработка команды /start"""
        if not self.check_subscription(message.from_user.id):
            self.show_subscription_request(message)
            return

        self.send_welcome(message)

    def show_subscription_request(self, message):
        """Показать запрос на подписку"""
        markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
        btn = types.KeyboardButton('Я подписался :)')
        markup.add(btn)

        self.bot.send_message(
            message.chat.id,
            'Привет! Подпишись пожалуйста на мой телеграмм канал. '
            'Тебе не сложно, а мне приятно =)\n'
            'https://t.me/marketplaces_infoo',
            reply_markup=markup
        )

    def send_welcome(self, message):
        """Приветственное сообщение"""
        send_msg = self.bot.send_message(
            message.chat.id,
            "Приветствую, на чём хочешь сэкономить? =)"
        )
        self.bot.register_next_step_handler(send_msg, self.handle_product_query)

    def handle_product_query(self, message):
        """Обработка запроса пользователя"""
        try:
            user_id = message.from_user.id
            chat_id = message.chat.id
            query = message.text

            print(f"[BOT] Запрос от пользователя {user_id} в чате {chat_id}: '{query}'")

            # Проверяем активную сессию
            if self.session_manager.has_active_session(user_id):
                self.bot.send_message(
                    chat_id,
                    "⏳ Ваш предыдущий запрос еще обрабатывается. Пожалуйста, подождите."
                )
                return

            # Создаем сессию
            session_info = self.session_manager.create_session(user_id, chat_id, query)

            # Отправляем краткое сообщение о начале поиска
            self.bot.send_message(
                chat_id,
                f"🔍 Ищу '{query}' на 3 маркетплейсах...\n"
                f"⏳ Поиск может занять до 3 минут..."
            )

            # Запускаем парсинг в отдельном потоке с уникальным идентификатором
            thread = threading.Thread(
                target=self.process_search_request,
                args=(session_info['session_id'], user_id, chat_id, query)
            )
            thread.daemon = True
            thread.start()

        except Exception as e:
            print(f'[BOT] Ошибка обработки запроса: {e}')
            self.bot.send_message(
                message.chat.id,
                "❌ Произошла ошибка при обработке запроса"
            )

    def process_search_request(self, session_id, user_id, chat_id, query):
        """Обработка поискового запроса (в отдельном потоке)"""
        print(f"[BOT][SESSION {session_id}] Начинаю обработку запроса для пользователя {user_id}: '{query}'")

        try:
            # Обновляем статус сессии
            self.session_manager.update_session_status(
                session_id,
                'searching'
            )

            # СОЗДАЕМ УНИКАЛЬНЫЙ PARSER для этой сессии
            multi_parser = MultiParser()

            print(f"[BOT][SESSION {session_id}] Запускаю поиск на всех маркетплейсах...")
            all_results = multi_parser.process_query(
                query,
                session_id  # Передаем session_id для уникальности
            )

            # Проверяем, что сессия еще активна (пользователь не отменил запрос)
            current_session = self.session_manager.get_session(user_id)
            if not current_session or current_session['session_id'] != session_id:
                print(f"[BOT][SESSION {session_id}] Сессия устарела, отменяю отправку результатов")
                return

            # Отправляем результаты пользователю
            self.send_all_results(
                chat_id,
                all_results,
                query,
                user_id,
                session_id
            )

            # Обновляем статус сессии
            self.session_manager.update_session_status(
                session_id,
                'completed'
            )

            print(f"[BOT][SESSION {session_id}] Запрос успешно обработан")

        except Exception as e:
            print(f"[BOT][SESSION {session_id}] Ошибка обработки запроса: {e}")
            import traceback
            traceback.print_exc()

            # Проверяем, что сессия еще активна
            current_session = self.session_manager.get_session(user_id)
            if current_session and current_session['session_id'] == session_id:
                self.bot.send_message(
                    chat_id,
                    "❌ Ошибка при поиске товаров"
                )
                self.session_manager.update_session_status(
                    session_id,
                    'error'
                )

    def send_all_results(self, chat_id, all_results, query, user_id, session_id):
        """Отправка результатов со всех маркетплейсов"""
        print(f"[BOT][SESSION {session_id}] Формирую результаты для отправки...")

        # Проверяем, что это все еще нужная сессия
        current_session = self.session_manager.get_session(user_id)
        if not current_session or current_session['session_id'] != session_id:
            print(f"[BOT][SESSION {session_id}] Сессия устарела, отменяю отправку")
            return

        # Создаем сообщение с результатами
        message_text = f"🔎 *Результаты поиска: '{query}'*\n\n"
        message_text += "=" * 40 + "\n\n"

        # Статистика по маркетплейсам
        successful = 0
        total = 0

        # Иконки и названия маркетплейсов
        marketplace_info = {
            'ozon': {'icon': '🟠', 'name': 'OZON'},
            'yandex': {'icon': '🟡', 'name': 'Яндекс Маркет'},
            'wildberries': {'icon': '🟣', 'name': 'Wildberries'}
        }

        # Собираем результаты по каждому маркетплейсу
        for marketplace in marketplace_info.keys():
            result = all_results.get(marketplace)
            icon = marketplace_info[marketplace]['icon']
            name = marketplace_info[marketplace]['name']

            message_text += f"{icon} *{name}*\n"
            total += 1

            if result and result.get('success', False) and 'product' in result:
                product = result['product']
                price = product.get('display_price', 'Цена не указана')
                product_name = product.get('product_name', 'Без названия')
                url = product.get('product_url', '')

                # Обрезаем слишком длинные названия
                if len(product_name) > 60:
                    product_name = product_name[:57] + "..."

                message_text += f"   📱 {product_name}\n"
                message_text += f"   💵 {price}\n"

                if url:
                    message_text += f"   🔗 [Перейти к товару]({url})\n"

                successful += 1

            elif result and 'error' in result:
                error_msg = result['error']
                message_text += f"   ❌ {error_msg}\n"
            else:
                message_text += "   ❌ Нет результатов\n"

            message_text += "\n"

        # Итоги
        message_text += "=" * 40 + "\n"
        message_text += f"📊 *Итоги:* {successful}/{total} маркетплейсов\n"

        # Самый дешевый товар
        cheapest = self.find_cheapest_product(all_results)
        if cheapest and cheapest.get('success', False):
            marketplace = cheapest['marketplace']
            product = cheapest['product']
            icon = marketplace_info[marketplace]['icon']
            name = marketplace_info[marketplace]['name']

            message_text += f"\n🏆 *САМЫЙ ДЕШЕВЫЙ ТОВАР:*\n"
            message_text += f"{icon} *{name}*\n"
            message_text += f"💵 *Цена:* {product.get('display_price', 'Цена не указана')}\n"

            product_name = product.get('product_name', 'Без названия')
            if len(product_name) > 50:
                product_name = product_name[:47] + "..."
            message_text += f"📱 *Название:* {product_name}\n"

            url = product.get('product_url', '')
            if url:
                message_text += f"🔗 [Купить]({url})"

        # Отправляем сообщение
        try:
            self.bot.send_message(
                chat_id,
                message_text,
                parse_mode='Markdown',
                disable_web_page_preview=True,
                reply_markup=self.get_results_keyboard(all_results)
            )
            print(f"[BOT][SESSION {session_id}] Результаты отправлены пользователю {user_id}")
        except Exception as e:
            print(f"[BOT][SESSION {session_id}] Ошибка отправки сообщения: {e}")
            # Пробуем отправить без форматирования
            plain_text = message_text.replace('*', '').replace('_', '')
            self.bot.send_message(
                chat_id,
                plain_text[:4000]
            )

    def get_results_keyboard(self, all_results):
        """Создает клавиатуру с кнопками для быстрого доступа"""
        markup = types.InlineKeyboardMarkup()

        # Добавляем кнопки только для успешных результатов
        for marketplace, result in all_results.items():
            if result and result.get('success', False) and 'product' in result:
                product = result['product']
                url = product.get('product_url', '')

                if url:
                    marketplace_names = {
                        'ozon': 'OZON',
                        'yandex': 'Яндекс',
                        'wildberries': 'WB'
                    }
                    name = marketplace_names.get(marketplace, marketplace)

                    button = types.InlineKeyboardButton(
                        text=f"🛒 {name}",
                        url=url
                    )
                    markup.add(button)

        return markup

    def find_cheapest_product(self, all_results):
        """Находит самый дешевый товар среди всех маркетплейсов"""
        cheapest = None
        cheapest_price = float('inf')

        for marketplace, result in all_results.items():
            if result and result.get('success', False) and 'product' in result:
                product = result['product']
                price_str = product.get('display_price', '')

                # Извлекаем числовое значение цены
                if price_str and 'Цена не указана' not in price_str:
                    try:
                        # Удаляем все символы кроме цифр
                        cleaned = ''.join(filter(str.isdigit, price_str))
                        if cleaned:
                            price = float(cleaned)
                            if price < cheapest_price:
                                cheapest_price = price
                                cheapest = {
                                    'marketplace': marketplace,
                                    'product': product,
                                    'price': price,
                                    'success': True
                                }
                    except:
                        continue

        return cheapest

    def handle_cancel(self, message):
        """Обработка команды /cancel"""
        try:
            user_id = message.from_user.id
            if self.session_manager.cancel_session(user_id):
                self.bot.send_message(
                    message.chat.id,
                    "✅ Ваш текущий запрос отменен. Вы можете начать новый поиск."
                )
            else:
                self.bot.send_message(
                    message.chat.id,
                    "ℹ️ У вас нет активных запросов для отмены."
                )
        except Exception as e:
            print(f'[BOT] Ошибка отмены запроса: {e}')
            self.bot.send_message(
                message.chat.id,
                "❌ Произошла ошибка при отмене запроса"
            )

    def handle_status(self, message):
        """Обработка команды /status"""
        try:
            user_id = message.from_user.id
            session = self.session_manager.get_session(user_id)

            if session:
                status_text = f"📊 *Статус сессии:*\n\n"
                status_text += f"• ID: `{session['session_id']}`\n"
                status_text += f"• Запрос: {session['query']}\n"

                if session['status'] == 'searching':
                    status_text += f"• Статус: 🔍 Поиск в процессе\n"
                    status_text += f"• Время: ~3 минуты\n"
                elif session['status'] == 'completed':
                    status_text += f"• Статус: ✅ Завершено\n"
                elif session['status'] == 'error':
                    status_text += f"• Статус: ❌ Ошибка\n"
                else:
                    status_text += f"• Статус: {session['status']}\n"

            else:
                status_text = "ℹ️ У вас нет активной сессии"

            self.bot.send_message(
                message.chat.id,
                status_text,
                parse_mode='Markdown'
            )

        except Exception as e:
            self.bot.send_message(
                message.chat.id,
                f"❌ Ошибка проверки статуса: {str(e)}"
            )

    def run(self):
        """Запуск бота"""
        print('[BOT] Бот запущен. Ожидаю команды /start')
        print('[BOT] Доступные команды:')
        print('  /start - начать поиск товаров')
        print('  /status - показать статус вашей сессии')

        try:
            self.bot.infinity_polling(timeout=10, long_polling_timeout=5)
        except Exception as e:
            print(f"[BOT] Ошибка polling: {e}")