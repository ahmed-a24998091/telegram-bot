'''AliExpress product check section: bot-owned green/yellow/red scoring from data the user provides.

No automatic reading of AliExpress or Alitools: neither offers a free legal channel
(official APIs need an approved developer account; product pages return empty shells
to server clients; Alitools has no public API and blocks non-browser clients).
The bot never guesses a colour when data is missing.'''
import re, time, threading, urllib.parse
import requests
import bot

ORIGINAL = bot.handle
STATE = {}
TTL = 3600

AR_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩٫٬٪', '0123456789.,%')

def normalize_digits(text):
    return str(text).translate(AR_DIGITS)

def extract_product_id(text):
    m = re.search(r'aliexpress\.[a-z.]+/(?:i|item)/(\d{6,})\.html', text)
    if m:
        return m.group(1)
    m = re.search(r'/item/(\d{6,})\.html', text)
    return m.group(1) if m else None

def is_ali_short_link(text):
    return bool(re.search(r'a\.aliexpress\.com/|aliexpress\.[a-z.]+/e/', text))

def parse_numbers(text):
    '''Extract rating/reviews/orders/seller percent from pasted or OCR text.'''
    t = normalize_digits(text).replace(',', '')
    found = {}
    m = re.search(r'(\d(?:[.,]\d{1,2})?)\s*(?:/\s*5|من\s*5|نجوم|نجمة|stars?)\b', t, re.I)
    if not m:
        m = re.search(r'(?:تقييم المنتج|تقييم|rating)[^\d]{0,12}(\d(?:[.,]\d{1,2})?)', t, re.I)
    if not m:
        m = re.search(r'(?<![\d.,])([34][.,]\d{1,2}|5[.,]0)(?![\d])', t)
    if m:
        try:
            rating = float(m.group(1).replace(',', '.'))
            if 0 < rating <= 5:
                found['rating'] = rating
        except ValueError:
            pass
    m = re.search(r'([\d.]+)\s*\+?\s*(?:مراجعات|مراجعة|مراجعين|تقييمات|آراء|reviews?|ratings?)\b', t, re.I)
    if not m:
        m = re.search(r'(?:مراجعات|مراجعة|تقييمات|آراء|reviews?|ratings?)[^\d]{0,15}([\d.]+)', t, re.I)
    if m:
        found['reviews'] = int(float(m.group(1)))
    m = re.search(r'([\d.]+)\s*\+?\s*(?:طلبات|طلب|مبيعات|عملية شراء|orders?|sold)\b', t, re.I)
    if not m:
        m = re.search(r'(?:طلبات|طلب|مبيعات|orders?|sold)[^\d]{0,15}([\d.]+)', t, re.I)
    if m:
        found['orders'] = int(float(m.group(1)))
    m = re.search(r'(?:البائع|التاجر|المتجر|seller|store)[^\d%]{0,20}(\d{2,3}(?:[.,]\d)?)\s*%', t, re.I)
    if not m:
        m = re.search(r'(\d{2,3}(?:[.,]\d)?)\s*%\s*(?:إيجابي|ايجابي|تقييم إيجابي|positive)', t, re.I)
    if m:
        try:
            seller = float(m.group(1).replace(',', '.'))
            if 0 < seller <= 100:
                found['seller'] = seller
        except ValueError:
            pass
    return found

def verdict(fields):
    '''Bot's own rubric. Returns (color, lines) or (None, missing-list) when data is insufficient.'''
    rating = fields.get('rating')
    reviews = fields.get('reviews')
    orders = fields.get('orders')
    seller = fields.get('seller')
    missing = []
    if rating is None:
        missing.append('التقييم من 5')
    if reviews is None and orders is None:
        missing.append('عدد المراجعات أو الطلبات')
    if rating is None or (reviews is None and orders is None):
        return None, missing
    weak = []
    if rating < 4.2:
        weak.append('التقييم أقل من 4.2')
    if reviews is not None and reviews < 10:
        weak.append('المراجعات أقل من 10')
    if seller is not None and seller < 90:
        weak.append('نسبة البائع أقل من 90%')
    if weak:
        return 'red', weak
    strong_count = (reviews is not None and reviews >= 100) or (orders is not None and orders >= 500)
    if rating >= 4.5 and strong_count and (seller is None or seller >= 95):
        return 'green', ['التقييم %.1f من 5' % rating, 'حجم مراجعات/طلبات كافٍ'] + (['البائع %.1f%%' % seller] if seller else ['نسبة البائع غير متاحة، الحكم على المنتج فقط'])
    notes = []
    if rating < 4.5:
        notes.append('التقييم بين 4.2 و4.5')
    if not strong_count:
        notes.append('حجم المراجعات/الطلبات محدود')
    if seller is not None and seller < 95:
        notes.append('نسبة البائع بين 90% و95%')
    if seller is None:
        notes.append('نسبة البائع غير متاحة، الحكم على المنتج فقط')
    return 'yellow', notes

COLOR_WORD = {'green': '🟢 أخضر', 'yellow': '🟡 أصفر', 'red': '🔴 أحمر'}
DISCLAIMER = 'ده تقييم البوت من الأرقام اللي وصلتني فعلاً، مش تقييم Alitools ولا علي إكسبرس نفسه.'
RUBRIC = 'المعايير: أخضر = تقييم 4.5+ ومراجعات 100+ (أو طلبات 500+) وبائع 95%+ إن توفر. أحمر = تقييم أقل من 4.2 أو مراجعات أقل من 10 أو بائع أقل من 90%. غير كده أصفر.'

def verdict_text(fields, source_label):
    color, notes = verdict(fields)
    if color is None:
        return 'مقدرش أطلع حكم من غير بيانات كافية، ومش هخمن لون. الناقص: ' + '، '.join(notes) + '. ابعت الأرقام أو سكرين شوت أوضح.'
    lines = ['الحكم على المنتج (' + source_label + '): ' + COLOR_WORD[color]]
    lines.extend('• ' + n for n in notes)
    if fields.get('seller') is None and color != 'red':
        lines.append('• نسبة البائع مش مقروءة، فالحكم مبني على المنتج بس')
    lines.append(RUBRIC)
    lines.append(DISCLAIMER)
    return '\n'.join(lines)

def parse_meta(html):
    '''Read only what the public product page serves any client before scripts run.'''
    m = re.search(r'og:title" content="([^"]+)"', html)
    title = m.group(1) if m else ''
    title = re.sub(r'\s*-\s*AliExpress.*$', '', title).strip()
    img = re.search(r'og:image" content="([^"]+)"', html)
    if len(title) < 8:
        return None
    return {'title': title[:250], 'image': img.group(1) if img else ''}

def fetch_item_meta(product_id):
    '''One plain GET of the robots-allowed public /item/ page, following the site's own
    redirects like a normal client. No guard bypass, no API calls, no retries.'''
    try:
        r = requests.get('https://www.aliexpress.com/item/%s.html' % product_id,
                         headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
                                  'Accept-Language': 'en-US,en;q=0.9'}, timeout=25)
        if r.status_code != 200 or len(r.text) < 5000:
            raise ValueError('shell too small')
        meta = parse_meta(r.text)
        if meta:
            print('ali_link_meta_ok', flush=True)
        return meta
    except Exception:
        print('ali_link_meta_failed', flush=True)
        return None

def similar_search_url(keywords):
    return 'https://www.aliexpress.com/wholesale?SearchText=' + urllib.parse.quote(normalize_digits(keywords).strip())

def similar_reply(keywords):
    return ('ده لينك بحث علي إكسبرس بكلماتك (صفحة البحث العامة):\n' + similar_search_url(keywords) +
            '\nمقدرش أتحقق من تقييم أي نتيجة جواه من غير بيانات. اختار بالمعايير: تقييم 4.5+، مراجعات 100+، بائع 95%+ إيجابي. '
            'بعتلي سكرين شوت أو أرقام أي نتيجة وأنا أحكم عليها بنفس المعايير.')

INTRO = ('قسم فحص منتجات علي إكسبرس. ابعت لينك المنتج، أو سكرين شوت لصفحته، أو الأرقام نفسها (التقييم من 5، عدد المراجعات أو الطلبات، نسبة البائع الإيجابية)، وأنا أطلع حكم 🟢/🟡/🔴 بمعايير معلنة.\n'
         'بصراحة: أقدر أقرأ اسم المنتج من الصفحة العامة، لكن التقييم والمراجعات والطلبات ونسبة البائع مفيش قناة قانونية مجانية توصلهم للسيرفر (الـ API الرسمي محتاج حساب مطور معتمد)، وAlitools نفسه مالوش API عام — فمش هستخدمه ولا أدّعي تقييمه. الحكم هنا حساب البوت من الأرقام اللي بتبعتها.\n'
         '/cancel للإلغاء.')

def state_of(chat):
    st = STATE.get(chat)
    if st and time.monotonic() - st.get('time', 0) > TTL:
        STATE.pop(chat, None)
        return None
    return st

def touch(chat, **kw):
    st = STATE.setdefault(chat, {'time': time.monotonic()})
    st.update(kw)
    st['time'] = time.monotonic()
    return st

def photo_bytes(msg):
    doc = msg.get('document', {})
    photo = msg.get('photo', [])
    if doc.get('mime_type', '').startswith('image/'):
        item, mime = doc, doc.get('mime_type')
    elif photo:
        item, mime = max(photo, key=lambda x: x.get('file_size', 0)), 'image/jpeg'
    else:
        return None, None
    if item.get('file_size', 0) > 8 * 1024 * 1024:
        return 'big', mime
    r = bot.tg('getFile', data={'file_id': item['file_id']})
    if not r.get('ok'):
        return None, mime
    resp = requests.get('https://api.telegram.org/file/bot' + bot.TELEGRAM_TOKEN + '/' + r['result']['file_path'], timeout=30)
    resp.raise_for_status()
    if len(resp.content) > 8 * 1024 * 1024:
        return 'big', mime
    return resp.content, mime


def handle(msg):
    if msg.get('chat', {}).get('type') != 'private':
        return ORIGINAL(msg)
    chat = msg['chat']['id']
    text = (msg.get('text') or msg.get('caption') or '').strip()
    st = state_of(chat)
    if text in ('/alicheck', '/menu_task alicheck'):
        touch(chat, awaiting=True)
        bot.send(chat, INTRO)
        return
    if text in ('/alisimilar', '/menu_task alisimilar'):
        bot.send(chat, 'اكتب /alisimilar وبعدها اسم المنتج أو كلماته (مثال: /alisimilar سماعة بلوتوث مقاومة للماء).')
        return
    if text == '/cancel' and st:
        STATE.pop(chat, None)
        bot.send(chat, 'اتلغى فحص المنتج.')
        return
    m = re.match(r'/alisimilar\s+(.+)', text)
    if m:
        touch(chat, awaiting=True)
        bot.send(chat, similar_reply(m.group(1)))
        return
    if text and re.search(r'منتج مشابه|عايز زيه|عاوز زيه|بديل ليه|بديل له', text) and (st or extract_product_id(text)):
        words = re.split(r'مشابه|زيه|بديل', text)[-1].strip(' .:،')
        if len(words) < 3 and st and st.get('title'):
            words = st['title'][:80]
        if len(words) >= 3:
            touch(chat, awaiting=True)
            bot.send(chat, similar_reply(words))
        else:
            touch(chat, awaiting=True)
            bot.send(chat, 'اكتب اسم المنتج أو كلماته عشان أجهز لينك البحث. مقدرش أتحقق من تقييم النتائج، بس أحكم على أي نتيجة تبعت بياناتها.')
        return
    pid = extract_product_id(text)
    if pid:
        meta = fetch_item_meta(pid)
        touch(chat, awaiting=True, product_id=pid, title=(meta or {}).get('title'))
        if meta and meta.get('title'):
            bot.send(chat, 'المنتج: ' + meta['title'][:200] +
                     '\nده كل اللي الصفحة العامة بتقوله لأي زائر قبل تسجيل الدخول: الاسم فقط. التقييم والمراجعات والطلبات ونسبة البائع بيتحملوا بطريقة مش متاحة قانوناً للسيرفر. ابعت سكرين شوت لصفحة المنتج أو اكتب الأرقام: التقييم من 5، عدد المراجعات أو الطلبات، ونسبة البائع الإيجابية لو ظاهرة.')
        else:
            bot.send(chat, 'وصلني لينك المنتج رقم ' + pid + '. زي ما وضحت، مقدرش أقرأ بياناته من الموقع تلقائياً. ابعت سكرين شوت لصفحة المنتج أو اكتب الأرقام: التقييم من 5، عدد المراجعات أو الطلبات، ونسبة البائع الإيجابية لو ظاهرة.')
        return
    if is_ali_short_link(text):
        touch(chat, awaiting=True)
        bot.send(chat, 'اللينك المختصر ده مفيهوش رقم المنتج، ومقدرش أفتحه من السيرفر. ابعت اللينك الكامل من صفحة المنتج أو الأرقام مباشرة.')
        return
    if (msg.get('photo') or msg.get('document', {}).get('mime_type', '').startswith('image/')) and st:
        data, mime = photo_bytes(msg)
        if data == 'big':
            bot.send(chat, 'الصورة أكبر من ٨ ميجابايت. ابعت سكرين شوت أصغر.')
            return
        if not data:
            bot.send(chat, 'مقدرتش أحمل الصورة دلوقتي. جرّب تاني أو اكتب الأرقام.')
            return
        try:
            ocr = bot.extract_image_text(data, mime)
        except Exception:
            print('ali_check_ocr_failed', flush=True)
            bot.send(chat, 'مقدرتش أقرأ الصورة دلوقتي. اكتب الأرقام: التقييم من 5، عدد المراجعات أو الطلبات، نسبة البائع الإيجابية.')
            return
        fields = parse_numbers(ocr)
        if not fields:
            bot.send(chat, 'قريت الصورة بس ملقيتش أرقام تقييم واضحة، ومش هخمن لون. ابعت سكرين شوت أوضح لجزء التقييم أو اكتب الأرقام.')
            return
        label = 'من سكرين شوت' + (' للمنتج ' + st['product_id'] if st.get('product_id') else '')
        bot.send(chat, verdict_text(fields, label))
        return
    if text and st and st.get('awaiting') and not text.startswith('/'):
        fields = parse_numbers(text)
        if not fields:
            bot.send(chat, 'مش قادر أستخرج أرقام من الرسالة دي. اكتبها بالشكل ده مثلاً: التقييم 4.7 من 5، المراجعات 230، البائع 96%. /cancel للإلغاء.')
            return
        label = 'من أرقامك' + (' للمنتج ' + st['product_id'] if st.get('product_id') else '')
        bot.send(chat, verdict_text(fields, label))
        return
    return ORIGINAL(msg)

bot.handle = handle
