.pragma library

// Навігація належить вікну. Ключі, варіанти й умови полів завжди надходять із settingsstudio.
// Ідентифікатори старих сторінок лишаються дійсними для s_sec та переходів з огляду.
const groups = [
    {id: "home", title: "Огляд", icon: "grid", pages: ["home"]},
    {id: "telegram", title: "Telegram", icon: "send", sub: "Канал, чат і сповіщення", pages: ["channel", "bot", "notify"]},
    {id: "posts", title: "Публікації", icon: "calendar", sub: "Розклад, підписи й правила", pages: ["plan", "publish", "sign", "content"]},
    {id: "media", title: "Медіа", icon: "wave", sub: "Пісні, обкладинки й відео", pages: ["songs", "covers", "video"]},
    {id: "appearance", title: "Інтерфейс", icon: "palette", sub: "Стиль, масштаб і меню", pages: ["look", "display", "ui"]},
    {id: "data", title: "Файли й копії", icon: "files", sub: "Архів, кошик і відновлення", pages: ["storage", "trash", "backup"]},
    {id: "pc", title: "Система", icon: "settings", sub: "Запуск, захист і оновлення", pages: ["system", "security", "check", "update"]}
]

const titles = {
    home: "Огляд", channel: "Канал і бот", bot: "Чат і доступ", notify: "Сповіщення",
    plan: "Розклад", publish: "Надсилання", sign: "Підписи", content: "Для каналу",
    songs: "Пісні", covers: "Обкладинки", video: "Відео", look: "Стиль і тема",
    display: "Масштаб і рух", ui: "Меню", storage: "Сховище", trash: "Кошик",
    backup: "Резервні копії", system: "Запуск", security: "Безпека", check: "Діагностика", update: "Оновлення"
}

// Картки з окремим віджетом мають custom, звичайні впізнаємо за ключем поля.
const move = {
    cover: "covers", covergal: "covers", inbox_auto: "storage", ui_scale: "display", lite_mode: "display", performance_profile: "display",
    trash: "trash", cloud: "backup", backup: "backup", move: "backup", pin: "security",
    selfcheck: "check", update: "update", confirm_on: "publish"
}
const labels = {
    quiet_from: "Початок тихих годин", quiet_to: "Кінець тихих годин",
    q_times: "Час публікації питання", q_target: "Куди надсилати питання",
    week_sum_time: "Час публікації підсумку", week_sum_target: "Куди надсилати підсумок",
    digest_time: "Час ранкового дайджесту", logo_pos: "Позиція логотипа",
    logo_size: "Розмір логотипа", logo_opacity: "Непрозорість логотипа",
    spotify_sig_text: "Текст посилання на Spotify", tiktok_sig_text: "Текст посилання на TikTok"
}
const names = {
    paused: "Швидкі налаштування", health: "Стан програми", sunday_plan: "Планування тижня",
    min_gap: "Ліміти й повтори", hour_check: "Перевірка й повторні спроби",
    notifytest: "Сповіщення від бота", chat: "Команди бота", pair: "Власники й глядачі",
    start_page: "Стартова сторінка й меню", lite_mode: "Продуктивність і рух", performance_profile: "Продуктивність і рух", autostart: "Запуск із Windows",
    selfcheck: "Перевірка системи", backup: "Копіювання й відновлення", ffmpeg: "Стиснення відео"
}
const aliases = {
    bot: "telegram телеграм токен botfather", tgacc: "вхід акаунт авторизація",
    autostart: "автозапуск ярлик трей перезапустити", pin: "пін пароль блокування",
    ffmpeg: "ffmpeg кодек", backup: "експорт імпорт відновити файл скинути налаштування пароль mlfbak",
    update: "оновити відкотити архів zip версія", pair: "прив’язка код адміністратор start",
    qstudio: "питання дня конструктор прев’ю попередній перегляд", selfcheck: "ресурси виправити", disk: "прибирання очистити", palette: "акцент палітра",
    covergal: "рамка сезонне", trash: "видалені повернути відновити", looks: "оформлення дизайн"
}

function build(schema, clean) {
    const pages = {}, nav = []
    for (const group of groups) {
        for (const id of group.pages)
            pages[id] = {id, group, title: titles[id], cards: []}
    }
    for (const section of schema) {
        // Нова секція з майбутньої версії сервера також має лишатися доступною.
        if (!pages[section.id])
            pages[section.id] = {id: section.id, group: groups[groups.length - 1], title: section.title, cards: []}
        for (const card of section.cards) {
            const key = card.custom || card.fields[0].key
            const dest = section.id === "home" ? "home" : move[key] || section.id
            pages[dest].cards.push(Object.assign({}, card, {
                id: key, title: names[key] || clean(card.title), sourceTitle: section.title,
                original: clean(card.title), hint: clean(card.hint),
                fields: card.fields.map(f => labels[f.key] ? Object.assign({}, f, {label: labels[f.key]}) : f)
            }))
        }
    }
    // Повна копія й інструкція переїзду мають іти поруч. Пауза доступна без прокрутки.
    for (const [id, first] of [["home", "paused"], ["backup", "backup"], ["storage", "archive_keep_days"]]) {
        const cards = pages[id].cards
        const at = cards.findIndex(c => c.id === first)
        if (at > 0) cards.unshift(cards.splice(at, 1)[0])
    }
    for (const group of groups) {
        const tabs = Object.values(pages).filter(p => p.group === group && p.cards.length)
        if (tabs.length) nav.push(Object.assign({}, group, {tabs}))
    }
    return {pages, nav}
}

function norm(s) {
    return (s || "").toLowerCase().replace(/[’'ʼ]/g, "").replace(/[-_]/g, " ").trim()
}

// Індексуємо підписи й довідку, без значень полів або облікових даних.
function index(nav, clean) {
    const rows = [], seen = new Set(), full = new Set()
    for (const group of nav) for (const page of group.tabs) {
        if (page.id !== "home")
            for (const c of page.cards) for (const f of c.fields) full.add(f.key)
    }
    for (const group of nav) for (const page of group.tabs) for (const c of page.cards) {
        const path = page.id === "home" ? group.title : group.title + "  /  " + page.title
        const context = norm([path, c.title, c.original, c.sourceTitle].join(" "))
        const link = {page: page.id, card: c.id, icon: group.icon, tab: page.title}
        rows.push(Object.assign({title: c.title, path, context, detail: norm(c.hint + " " + (aliases[c.id] || ""))}, link))
        for (const f of c.fields) {
            // Дублікати швидких перемикачів ведуть до повної сторінки.
            if ((page.id === "home" && full.has(f.key)) || seen.has(f.key)) continue
            seen.add(f.key)
            const detail = [f.key, f.help, f.ph].concat((f.options || []).map(o => o[1])).join(" ")
            rows.push(Object.assign({title: clean(f.label), path: path + "  /  " + c.title,
                                     context, detail: norm(detail), field: f}, link))
        }
    }
    return rows
}

function search(rows, query) {
    const q = norm(query)
    if (!q) return []
    const words = q.split(/\s+/), matches = []
    for (const row of rows) {
        const title = norm(row.title)
        const local = title + " " + row.detail
        const full = local + " " + row.context
        if (!words.every(word => full.includes(word))) continue
        if (row.field && !words.some(word => local.includes(word))) continue
        const score = !row.field && norm(row.tab) === q ? -1 : title === q ? 0 : title.startsWith(q) ? 1 : title.includes(q) ? 2 :
                      words.every(word => local.includes(word)) ? 3 : 4
        matches.push({row, score, order: matches.length})
    }
    return matches.sort((a, b) => a.score - b.score || a.order - b.order).map(m => m.row)
}

function modified(key, values, defaults) {
    return key !== "paused" && key in defaults && JSON.stringify(values[key]) !== JSON.stringify(defaults[key])
}
