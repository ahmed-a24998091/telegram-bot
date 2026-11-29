# -*- coding: utf-8 -*-
"""تحليل أسلوب الكتابة بالأرقام فقط: قياسات حسابية من نصوص يرسلها المستخدم بنفسه.
لا أحكام على الكاتب ولا نسب ذكاء اصطناعي ولا تقييم جودة؛ أرقام وصفية بس.
العينات والملف الشخصي محفوظة لكل شات على حدة في قاعدة البيانات."""
import re
import json
import bot
import memory_bot
from bounded_dict import TTLMap

STORE = memory_bot.STORE
INTAKE = TTLMap(1800, 100)   # chat_id -> True أثناء جمع العينات

STOP = {'في', 'من', 'على', 'إلى', 'الى', 'عن', 'أن', 'ان', 'إن', 'ده', 'دي', 'دا', 'the', 'and', 'is', 'a', 'to',
        'يعني', 'بس', 'كان', 'بيت', 'ولا', 'لما', 'لو', 'مش', 'انا', 'أنا', 'انت', 'أنت', 'هو', 'هي', 'ده',
        'في', 'عند', 'كل', 'بعد', 'قبل', 'او', 'أو', 'يا', 'مع', 'علي', 'فيه', 'فى', 'كده', 'كدا'}
DIALECT = ['عايز', 'عاوز', 'كده', 'كدا', 'بقى', 'أوي', 'اوي', 'قوي', 'ليه', 'إيه', 'ايه', 'دلوقتي', 'بتاع',
           'عشان', 'علشان', 'لسه', 'كمان', 'برضه', 'برضو', 'زي', 'حاجة', 'ماشي', 'يعني', 'بصراحة', 'خالص']
EMOJI = re.compile('[\U0001F000-\U0001FAFF☀-➿⬀-⯿️\u200d]+')


def _words(text):
    return [w for w in re.findall(r'[\w\u0600-\u06ff]+', text, re.UNICODE) if len(w) > 1]


def analyze(samples):
    """قياسات رقمية من قائمة نصوص. مفيش أي استدلال على هوية الكاتب أو جودته."""
    texts = [s.strip() for s in samples if s and s.strip()]
    if not texts:
        return None
    per_msg_words = []
    sentences = 0
    questions = 0
    punct = {'،': 0, '.': 0, '!': 0, '؟': 0, '?': 0}
    emoji = 0
    freq = {}
    dialect_hits = 0
    total_words = 0
    for t in texts:
        words = _words(t)
        per_msg_words.append(len(words))
        total_words += len(words)
        low = t.casefold()
        for marker in DIALECT:
            dialect_hits += len(re.findall(r'(?:^|\s)' + re.escape(marker) + r'(?:\s|$|[؟?،,.!])', low))
        for ch in punct:
            punct[ch] += t.count(ch)
        emoji += len(EMOJI.findall(t))
        questions += t.count('؟') + t.count('?')
        parts = [p for p in re.split(r'[.!؟?\n]+', t) if p.strip()]
        sentences += max(1, len(parts))
        for w in set(words):
            key = w.casefold()
            if key not in STOP and len(key) > 2:
                freq[key] = freq.get(key, 0) + 1
    n = len(texts)
    avg_words = round(total_words / n, 1)
    avg_sentence = round(total_words / max(1, sentences), 1)
    top = sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    return {
        'samples': n, 'words': total_words, 'avg_words': avg_words,
        'avg_sentence': avg_sentence, 'questions': questions,
        'punct': punct, 'emoji': emoji, 'top': top, 'dialect_hits': dialect_hits,
        'dialect_ratio': round(dialect_hits / max(1, total_words) * 100, 1),
    }


def report(stats):
    """عرض الأرقام كما هي، مع إخلاء صريح إنها وصف حسابي مش حكم."""
    top = '، '.join('%s (×%d)' % (w, c) for w, c in stats['top']) or 'مفيش تكرار واضح'
    p = stats['punct']
    return ('تحليل أسلوبك بالأرقام من %d نص (%d كلمة):\n'
            'متوسط الكلمات في النص: %s\n'
            'متوسط طول الجملة: %s كلمة\n'
            'علامات استفهام: %d | تعجب: %d | فاصلة عربية: %d | نقطة: %d\n'
            'إيموجي: %d\n'
            'كلمات عامية مصرية مميزة: %d (%s%% من كلماتك)\n'
            'أكثر كلماتك تكرارًا: %s\n'
            'الأرقام دي وصف حسابي لنصوصك بس، مش تقييم لجودتها ولا حكم على الكاتب. ممكن تطلب "اكتب كذا بأسلوبي" وأنا ألتزم بالمقاييس دي في الطول والإيقاع.'
            % (stats['samples'], stats['words'], stats['avg_words'], stats['avg_sentence'],
               p['؟'] + p['?'], p['!'], p['،'], p['.'], stats['emoji'],
               stats['dialect_hits'], stats['dialect_ratio'], top))


def style_hint(profile):
    """تعليمة قصيرة للنموذج لما يطلب الكتابة بأسلوبه؛ أرقام قياس فقط."""
    if not profile:
        return ''
    return (' قياسات أسلوب المستخدم المحسوبة من نصوصه هو: متوسط %s كلمة في النص، جمل حوالي %s كلمة، '
            'إيموجي %d في عيناته، كلمات عامية مصرية بنسبة حوالي %s%%. اكتب بطول وإيقاع قريب من المقاييس دي، '
            'من غير ادعاء إنك المستخدم ولا تقليد حرفي لنصوصه.'
            % (profile.get('avg_words', '?'), profile.get('avg_sentence', '?'),
               profile.get('emoji', 0), profile.get('dialect_ratio', 0)))


def wants_own_style(text):
    return bool(re.search(r'بأسلوبي|باسلوبي|زي أسلوبي|زى اسلوبى|بنفس أسلوبي|على أسلوبي', text or ''))


BASE_SEND = bot.send
BASE_ANSWER = bot.answer
BASE_SYSTEM = bot.SYSTEM
BASE_HANDLE = bot.handle


def style_answer(chat_id, text):
    if wants_own_style(text):
        profile = STORE.style_profile(chat_id)
        if profile:
            bot.SYSTEM = BASE_SYSTEM + style_hint(profile)
            try:
                return BASE_ANSWER(chat_id, text)
            finally:
                bot.SYSTEM = BASE_SYSTEM
    return BASE_ANSWER(chat_id, text)


def handle(msg):
    if msg.get('chat', {}).get('type') != 'private':
        return BASE_HANDLE(msg)
    chat = msg['chat']['id']
    text = (msg.get('text') or '').strip()
    low = text.casefold()
    if text == '/style':
        count = STORE.style_count(chat)
        has = bool(STORE.style_profile(chat))
        bot.send(chat, ('عندك %d عينة محفوظة%s.\nابعت "حلل أسلوبي" وبعدين الصق نصوص من كلامك واحد ورا التاني، '
                        'ولما تخلص ابعت "خلصت" يطلعلك التحليل بالأرقام. /style_clear يمسح كل حاجة. '
                        'التحليل قياسات حسابية بس، مش حكم على الكتابة ولا كشف ذكاء اصطناعي.'
                        % (count, ' وفيه ملف أسلوب جاهز' if has else '')))
        return
    if text == '/style_clear':
        STORE.style_clear(chat)
        INTAKE.pop(chat, None)
        bot.send(chat, 'اتمسحت كل عينات الأسلوب والملف المحفوظ لشاتك.')
        return
    if low in ('حلل أسلوبي', 'حلل اسلوبي', '/style_add'):
        STORE.style_clear_samples(chat)
        INTAKE[chat] = True
        bot.send(chat, 'تمام، ابعت نصوص من كتابتك واحد ورا التاني (لحد 50 نص). لما تخلص ابعت "خلصت". /cancel يلغي.')
        return
    if INTAKE.get(chat):
        if low in ('خلصت', 'خلص', '/style_done'):
            INTAKE.pop(chat, None)
            samples = STORE.style_samples(chat)
            stats = analyze(samples)
            if not stats or stats['samples'] < 3:
                bot.send(chat, 'محتاج 3 نصوص على الأقل عشان الأرقام تبقى معبّرة. ابعت "حلل أسلوبي" وجرب تاني.')
                return
            STORE.style_save_profile(chat, stats)
            bot.send(chat, report(stats))
            return
        if text.startswith('/'):
            INTAKE.pop(chat, None)
            return BASE_HANDLE(msg)
        if len(text) >= 20:
            STORE.style_add(chat, text)
            bot.send(chat, 'اتحفظت (%d/50). ابعت اللي بعدها أو "خلصت".' % STORE.style_count(chat))
        else:
            bot.send(chat, 'النص قصير أوي (أقل من 20 حرف). ابعت نص أطول أو "خلصت".')
        return
    return BASE_HANDLE(msg)


bot.answer = style_answer
bot.handle = handle

MENU_HELP = ('تحليل أسلوب كتابتك بالأرقام: ابعت "حلل أسلوبي" والصق نصوص من كلامك، وبعدها "خلصت". '
             'يطلع قياسات زي متوسط طول الجملة وأكثر كلماتك، وتقدر تطلب "اكتب كذا بأسلوبي". '
             'القياسات وصف حسابي لنصوصك، مش تقييم ولا كشف ذكاء اصطناعي، والعينات خاصة بشاتك بس.')
