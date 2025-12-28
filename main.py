import json
import os
import random
import shlex  # Dla parsowania z cudzysłowami
from collections import Counter
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, CallbackContext

TOKEN = '8117689530:AAHt4pPjDuTR4zQXzKUw6jqTZvwH3T43qhM'
JSON_FILE = 'meals.json'

# Mapowanie kategorii (użytkownik podaje lowercase bez znaków, my wyświetlamy poprawnie)
CATEGORIES = {
    'sniadanie': 'Śniadanie',
    'obiad': 'Obiad',
    'kolacja': 'Kolacja'
}

# Mapowanie dni (lowercase bez polskich znaków na pełne nazwy)
DAYS = {
    'poniedzialek': 'Poniedziałek',
    'wtorek': 'Wtorek',
    'sroda': 'Środa',
    'czwartek': 'Czwartek',
    'piatek': 'Piątek',
    'sobota': 'Sobota',
    'niedziela': 'Niedziela'
}

# Funkcja do ładowania danych z JSON
def load_meals():
    if not os.path.exists(JSON_FILE):
        # Tworzymy plik z przykładowowymi daniami, jeśli nie istnieje
        default_meals = {
            'sniadanie': [{'name': 'Owsianka', 'ingredients': 'mleko,banan,orzechy'}],
            'obiad': [{'name': 'Kurczak z ryżem', 'ingredients': 'kurczak,ryż,warzywa'}],
            'kolacja': [{'name': 'Sałatka', 'ingredients': 'sałata,pomidor,ogórek'}]
        }
        with open(JSON_FILE, 'w') as f:
            json.dump(default_meals, f)
        return default_meals
    with open(JSON_FILE, 'r') as f:
        return json.load(f)

# Funkcja do zapisywania danych do JSON
def save_meals(meals):
    with open(JSON_FILE, 'w') as f:
        json.dump(meals, f)

# Funkcja pomocnicza do pobrania wszystkich dań z globalnymi ID (w kolejności kategorii)
def get_all_dishes_with_global_ids(meals):
    all_dishes = []
    global_id = 1
    for cat_key in CATEGORIES.keys():  # Kolejność: sniadanie, obiad, kolacja
        for dish in meals.get(cat_key, []):
            all_dishes.append({
                'global_id': global_id,
                'category_key': cat_key,
                'dish': dish
            })
            global_id += 1
    return all_dishes

# Komenda /start
async def start(update: Update, context: CallbackContext) -> None:
    await update.message.reply_text('Hej. Moim zadaniem jest ułożyć dla Ciebie plan posiłków. Użyj komendy /plan lub /plan_week.')

# Komenda /help
async def help_command(update: Update, context: CallbackContext) -> None:
    help_text = (
        'Dostępne komendy:\n'
        '/plan - Generuj plan na jeden dzień\n'
        '/plan_week - Generuj plan na cały tydzień (w jednej wiadomości)\n'
        '/add [kategoria] "[nazwa dania]" "[składniki po przecinku]" - Dodaj danie (kategorie: sniadanie, obiad, kolacja). Użyj prostych cudzysłowów (" lub \') jeśli są spacje!\n'
        '/delete [globalne ID] - Usuń danie po globalnym ID (np. /delete 8)\n'
        '/list - Wyświetl listę wszystkich dań z globalną numeracją (ID) per kategoria\n'
        '/info [globalne ID] - Wyświetl składniki dla dania po globalnym ID (np. /info 8)\n'
        '/shopping [globalne ID1] [ID2] ... - Generuj listę zakupów na podstawie składników z podanych dań (np. /shopping 1 2 3). Duplikaty ID są ignorowane, powtarzające się składniki zliczane (np. Cebula x2).\n'
        '/slist - Wyświetl interaktywną listę dań do wyboru (kliknij, aby wybrać kilka), potem generuj listę zakupów na podstawie wyborów.'
    )
    await update.message.reply_text(help_text)

# Komenda /add
async def add(update: Update, context: CallbackContext) -> None:
    text = update.message.text  # Pobierz surowy tekst wiadomości
    
    # Normalizacja: Zastąp krzywe/typograficzne cudzysłowy na proste
    text = text.replace('“', '"').replace('”', '"').replace('‘', "'").replace('’', "'")
    
    try:
        # Użyj shlex do parsowania z cudzysłowami
        parts = shlex.split(text)
        if len(parts) < 4:  # /add + kategoria + "nazwa" + "składniki"
            await update.message.reply_text('Użycie: /add [kategoria] "[nazwa dania]" "[składniki po przecinku]" \nPrzykład: /add obiad "Makaron z boczkiem" "makaron,boczek,gorgonzola,czosnek,pietruszka,śmietanka 30%" \nUżyj prostych cudzysłowów (" lub \')!')
            return
        
        command = parts[0]  # To '/add' – ignorujemy
        category_key = parts[1].lower()
        if category_key not in CATEGORIES:
            await update.message.reply_text('Nieprawidłowa kategoria. Dostępne: sniadanie, obiad, kolacja.')
            return
        
        name = parts[2]
        ingredients = parts[3]  # Zakładamy, że składniki to jeden string w cudzysłowie
        
        # Jeśli użytkownik poda więcej części (np. dodatkowe składniki), połącz je
        if len(parts) > 4:
            ingredients += ' ' + ' '.join(parts[4:])
        
        # Oczyszczanie: Usuń otaczające cudzysłowy (proste, pojedyncze, krzywe) z name i ingredients
        name = name.strip('"\'“”‘’')
        ingredients = ingredients.strip('"\'“”‘’')
        
        # Walidacja: Jeśli po oczyszczeniu coś jest puste, błąd
        if not name or not ingredients:
            await update.message.reply_text('Błąd: Nazwa dania lub składniki są puste po parsowaniu. Sprawdź cudzysłowy i unikaj krzywych („ ”).')
            return
        
        meals = load_meals()
        if category_key not in meals:
            meals[category_key] = []
        meals[category_key].append({'name': name, 'ingredients': ingredients})
        save_meals(meals)
        await update.message.reply_text('Posiłek został dodany do listy. Sprawdź to ziom /list')
    except ValueError as e:
        await update.message.reply_text(f'Błąd parsowania: Użyj prostych cudzysłowów wokół nazwy i składników. Szczegóły: {str(e)}')

# Komenda /delete
async def delete(update: Update, context: CallbackContext) -> None:
    args = context.args
    if len(args) != 1:
        await update.message.reply_text('Użycie: /delete [globalne ID] (np. /delete 8)')
        return
    
    meals = load_meals()
    
    try:
        global_id = int(args[0])
        all_dishes = get_all_dishes_with_global_ids(meals)
        for item in all_dishes:
            if item['global_id'] == global_id:
                cat_key = item['category_key']
                dish_name = item['dish']['name']
                # Usuń danie z kategorii (znajdź po nazwie, bo indeksy mogą się nie zgadzać)
                meals[cat_key] = [d for d in meals[cat_key] if d['name'] != dish_name]
                save_meals(meals)
                await update.message.reply_text(f'Usunięto danie "{dish_name}" (globalne ID {global_id}) z kategorii {CATEGORIES[cat_key]}.')
                return
        await update.message.reply_text(f'Nie znaleziono dania o globalnym ID {global_id}. Sprawdź /list.')
    except ValueError:
        await update.message.reply_text('Argument musi być numerem (globalne ID).')

# Komenda /list
async def list_meals(update: Update, context: CallbackContext) -> None:
    meals = load_meals()
    all_dishes = get_all_dishes_with_global_ids(meals)
    if not all_dishes:
        await update.message.reply_text('Brak dań w żadnej kategorii.')
        return
    
    response = []
    current_cat = None
    for item in all_dishes:
        cat_key = item['category_key']
        cat_name = CATEGORIES[cat_key]
        if cat_name != current_cat:
            if current_cat is not None:  # Dodaj przerwę przed nową kategorią (oprócz pierwszej)
                response.append('\n')
            response.append(f'<b>{cat_name.upper()}:</b>\n')
            current_cat = cat_name
        dish = item['dish']
        global_id = item['global_id']
        response.append(f'<b>{global_id}. {dish["name"]}</b>\n<i>[{dish["ingredients"]}]</i>\n')
    await update.message.reply_text(''.join(response), parse_mode='HTML')

# Komenda /info
async def info(update: Update, context: CallbackContext) -> None:
    args = context.args
    if len(args) != 1:
        await update.message.reply_text('Użycie: /info [globalne ID] (np. /info 8)')
        return
    
    meals = load_meals()
    
    try:
        global_id = int(args[0])
        all_dishes = get_all_dishes_with_global_ids(meals)
        for item in all_dishes:
            if item['global_id'] == global_id:
                cat_name = CATEGORIES[item['category_key']]
                dish = item['dish']
                response = f'{cat_name}: {dish["name"]} [{dish["ingredients"]}]'
                await update.message.reply_text(response)
                return
        await update.message.reply_text(f'Nie znaleziono dania o globalnym ID {global_id}. Sprawdź /list.')
    except ValueError:
        await update.message.reply_text('Argument musi być numerem (globalne ID).')

# Komenda /shopping
async def shopping(update: Update, context: CallbackContext) -> None:
    args = context.args
    if not args:
        await update.message.reply_text('Użycie: /shopping [globalne ID1] [ID2] ... (np. /shopping 1 2 3)')
        return
    
    try:
        # Konwertuj na unikalne inty (set usuwa duplikaty)
        ids = set(int(arg) for arg in args)
    except ValueError:
        await update.message.reply_text('Wszystkie argumenty muszą być numerami (globalne ID).')
        return
    
    meals = load_meals()
    all_dishes = get_all_dishes_with_global_ids(meals)
    
    # Zbieraj składniki z podanych ID
    ingredients_counter = Counter()
    original_names = {}  # Zachowaj oryginalną wielkość liter
    skipped_ids = []
    
    for id in ids:
        found = False
        for item in all_dishes:
            if item['global_id'] == id:
                # Split składników po ',', trim spacje
                ing_list = [ing.strip() for ing in item['dish']['ingredients'].split(',') if ing.strip()]
                for ing in ing_list:
                    ing_lower = ing.lower()  # Do zliczania
                    if ing_lower not in original_names:
                        original_names[ing_lower] = ing  # Zachowaj oryginalną formę
                    ingredients_counter[ing_lower] += 1
                found = True
                break
        if not found:
            skipped_ids.append(str(id))
    
    if not ingredients_counter:
        response = 'Brak składników do listy zakupów.'
        if skipped_ids:
            response += f'\nPominięto nieznane ID: {", ".join(skipped_ids)}'
        await update.message.reply_text(response)
        return
    
    # Buduj listę: Sortuj alfabetycznie po lowercase
    response_lines = []
    for ing_lower in sorted(ingredients_counter.keys()):
        count = ingredients_counter[ing_lower]
        original_ing = original_names[ing_lower]
        if count > 1:
            response_lines.append(f'{original_ing} x{count}')
        else:
            response_lines.append(original_ing)
    
    response = 'Lista zakupów:\n' + '\n'.join(response_lines)
    if skipped_ids:
        response += f'\n\nPominięto nieznane ID: {", ".join(skipped_ids)}'
    
    await update.message.reply_text(response)

# Komenda /slist z paginacją i podziałem kategorii
async def slist(update: Update, context: CallbackContext) -> None:
    meals = load_meals()
    all_dishes = get_all_dishes_with_global_ids(meals)
    if not all_dishes:
        await update.message.reply_text('Brak dań do wyboru.')
        return
    
    # Inicjuj wybrane ID i stronę w user_data
    context.user_data['selected_ids'] = set()
    context.user_data['current_page'] = 0  # Zaczynamy od strony 0
    
    # Wyślij pierwszą stronę
    await send_slist_page(update.message, context, all_dishes)

# Funkcja pomocnicza do wysyłania/aktualizacji strony w /slist (POPRAWKA: Lepszy warunek na edycję)
async def send_slist_page(message, context: CallbackContext, all_dishes):
    page_size = 20  # Liczba dań na stronę (można zmienić)
    current_page = context.user_data.get('current_page', 0)
    total_pages = (len(all_dishes) + page_size - 1) // page_size  # Oblicz całkowitą liczbę stron
    
    # Slice listy dań dla bieżącej strony
    start = current_page * page_size
    end = start + page_size
    page_dishes = all_dishes[start:end]
    
    # Buduj tekst dla strony (z nagłówkami kategorii i przerwami)
    response = []
    current_cat = None
    for item in page_dishes:
        cat_key = item['category_key']
        cat_name = CATEGORIES[cat_key]
        if cat_name != current_cat:
            if current_cat is not None:
                response.append('\n')  # Przerwa przed nową kategorią
            response.append(f'<b>{cat_name.upper()}:</b>\n')
            current_cat = cat_name
        dish = item['dish']
        gid = item['global_id']
        selected = context.user_data.get('selected_ids', set())
        mark = '✅ ' if gid in selected else ''
        response.append(f'<b>{mark}{gid}. {dish["name"]}</b>\n<i>[{dish["ingredients"]}]</i>\n')
    
    text = ''.join(response) or 'Brak dań na tej stronie.'
    
    # Buduj klawiaturę dla dań na tej stronie
    keyboard = []
    for item in page_dishes:
        gid = item['global_id']
        name = item['dish']['name']
        button_text = f"{gid} {name}"
        keyboard.append([InlineKeyboardButton(button_text, callback_data=f'select_{gid}')])
    
    # Dodaj przyciski nawigacyjne, jeśli potrzeba (tylko jeśli >1 strona)
    nav_row = []
    if current_page > 0:
        nav_row.append(InlineKeyboardButton("◀ Poprzednia", callback_data=f'prev_page_{current_page}'))
    if current_page < total_pages - 1:
        nav_row.append(InlineKeyboardButton("Następna ▶", callback_data=f'next_page_{current_page}'))
    if nav_row:
        keyboard.append(nav_row)
    
    # Dodaj przycisk "Generuj listę"
    keyboard.append([InlineKeyboardButton("Generuj listę", callback_data='generate')])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # POPRAWKA: Sprawdź, czy wiadomość jest od bota (edytowalna)
    if message.from_user and message.from_user.id == context.bot.id:
        await message.edit_text(text, parse_mode='HTML', reply_markup=reply_markup)
    else:
        await message.reply_text(text, parse_mode='HTML', reply_markup=reply_markup)

# Handler dla callbacków (kliknięcia w przyciski w /slist, z paginacją)
async def button_handler(update: Update, context: CallbackContext) -> None:
    query = update.callback_query
    data = query.data
    meals = load_meals()
    all_dishes = get_all_dishes_with_global_ids(meals)
    
    if data.startswith('select_'):
        # Toggle wyboru
        global_id = int(data.split('_')[1])
        selected = context.user_data.get('selected_ids', set())
        if global_id in selected:
            selected.remove(global_id)
        else:
            selected.add(global_id)
        context.user_data['selected_ids'] = selected
        
        # Zaktualizuj bieżącą stronę (nie zmieniaj strony)
        await send_slist_page(query.message, context, all_dishes)
        await query.answer('Wybrano/odznaczono danie.')
    
    elif data.startswith('prev_page_') or data.startswith('next_page_'):
        # Zmiana strony
        current_page = int(data.split('_')[2])
        if data.startswith('prev_'):
            context.user_data['current_page'] = max(0, current_page - 1)
        else:
            context.user_data['current_page'] = current_page + 1
        
        await send_slist_page(query.message, context, all_dishes)
        await query.answer('Zmieniono stronę.')
    
    elif data == 'generate':
        selected_ids = context.user_data.get('selected_ids', set())
        if not selected_ids:
            await query.answer('Nie wybrano żadnych dań.')
            return
        
        # Generuj listę zakupów (jak w /shopping, bez sekcji wybranych posiłków)
        ingredients_counter = Counter()
        original_names = {}
        for gid in selected_ids:
            for item in all_dishes:
                if item['global_id'] == gid:
                    ing_list = [ing.strip() for ing in item['dish']['ingredients'].split(',') if ing.strip()]
                    for ing in ing_list:
                        ing_lower = ing.lower()
                        if ing_lower not in original_names:
                            original_names[ing_lower] = ing
                        ingredients_counter[ing_lower] += 1
                    break
        
        if not ingredients_counter:
            shopping_text = 'Brak składników do listy zakupów.'
        else:
            shopping_lines = []
            for ing_lower in sorted(ingredients_counter.keys()):
                count = ingredients_counter[ing_lower]
                original_ing = original_names[ing_lower]
                if count > 1:
                    shopping_lines.append(f'{original_ing} x{count}')
                else:
                    shopping_lines.append(original_ing)
            shopping_text = 'Lista zakupów:\n' + '\n'.join(shopping_lines)
        
        # Wyślij nową wiadomość (tylko lista zakupów)
        await query.message.reply_text(shopping_text)
        
        # Wyczyść wybory i usuń klawiaturę z oryginalnej wiadomości
        context.user_data['selected_ids'] = set()
        context.user_data['current_page'] = 0
        await query.edit_message_reply_markup(reply_markup=None)
        await query.answer('Lista zakupów wygenerowana!')

# Funkcja do generowania jednego dnia
def generate_day(meals, available_dishes):
    day_plan = []
    all_dishes_list = get_all_dishes_with_global_ids(meals)  # Pobierz globalne ID
    for cat_key, cat_name in CATEGORIES.items():
        if cat_key in available_dishes and available_dishes[cat_key]:
            dish = random.choice(available_dishes[cat_key])
            # Znajdź globalne ID dla tego dania (porównaj całe danie, aby obsługiwać duplikaty nazw)
            global_id = '?'
            for item in all_dishes_list:
                if item['category_key'] == cat_key and item['dish'] == dish:
                    global_id = str(item['global_id'])
                    break
            formatted = f'<b>{cat_name}: {dish["name"]}</b>\n<i>[{dish["ingredients"]}] [{global_id}]</i>'
            day_plan.append(formatted)
            # Usuwamy użyte danie, aby uniknąć powtórzeń w tygodniu
            available_dishes[cat_key].remove(dish)
        else:
            day_plan.append(f'<b>{cat_name}:</b> Brak dań – dodaj nowe!')
    return day_plan

# Komenda /plan
async def plan(update: Update, context: CallbackContext) -> None:
    meals = load_meals()
    day_plan = generate_day(meals, {cat: list(dishes) for cat, dishes in meals.items() if cat in CATEGORIES})  # Kopia dla jednodniowego planu
    response = ''
    for i, line in enumerate(day_plan, 1):
        response += f'<b>{i}.</b> {line}\n\n'
    await update.message.reply_text(response or 'Brak dań w żadnej kategorii.', parse_mode='HTML')

# Komenda /plan_week
async def plan_week(update: Update, context: CallbackContext) -> None:
    meals = load_meals()
    available_dishes = {cat: list(dishes) for cat, dishes in meals.items() if cat in CATEGORIES}
    
    for cat in CATEGORIES:
        if cat not in available_dishes or len(available_dishes[cat]) < 7:
            await update.message.reply_text(f'Za mało dań w kategorii {CATEGORIES[cat]} (potrzeba co najmniej 7 na tydzień bez powtórzeń). Dodaj więcej!')
            return
    
    days = ['Poniedziałek', 'Wtorek', 'Środa', 'Czwartek', 'Piątek', 'Sobota', 'Niedziela']
    response = ''
    for day_name in days:
        day_plan = generate_day(meals, available_dishes)
        response += f'<b>{day_name.upper()}</b>\n'
        for i, line in enumerate(day_plan, 1):
            response += f'<b>{i}.</b> {line}\n'
        response += '\n'
    await update.message.reply_text(response or 'Brak dań w żadnej kategorii.', parse_mode='HTML')

def main() -> None:
    application = Application.builder().token(TOKEN).build()

    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('help', help_command))
    application.add_handler(CommandHandler('add', add))
    application.add_handler(CommandHandler('delete', delete))
    application.add_handler(CommandHandler('list', list_meals))
    application.add_handler(CommandHandler('info', info))
    application.add_handler(CommandHandler('shopping', shopping))
    application.add_handler(CommandHandler('plan', plan))
    application.add_handler(CommandHandler('plan_week', plan_week))
    application.add_handler(CommandHandler('slist', slist))
    application.add_handler(CallbackQueryHandler(button_handler))

    application.run_polling()

if __name__ == '__main__':
    main()