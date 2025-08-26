# abandoned
import re
from deep_translator import GoogleTranslator
import time
translate_en_zh = GoogleTranslator(source='en', target='zh-TW')
translate_zh = GoogleTranslator(source='auto', target='zh-TW')

# split sentence by symbol
SYMBOLS = {",", "。", "，", "!", "！", "?", "？", "\n", "\t"}


def find_non_chinese_words(text: str):
    # English
    pattern = r'[a-zA-Z]+?[a-zA-Z\'\x20]+'
    words = re.findall(pattern, text)
    words = [word for word in words if not word.isupper()]
    if len(words) > 0:
        trans_list = translate_en_zh.translate("、".join(words)).split("、")
        # print("trans_list :",trans_list)
        for index, word in enumerate(words):
            time.sleep(0.05)
            text = text.replace(word, trans_list[index].strip(), 1)
    # jap & korean
    pattern = r'[^\u4e00-\u9fffa-zA-Z\W\d]+?[^\u4e00-\u9fffa-zA-Z\d]+'
    words = re.findall(pattern, text)
    if len(words) > 0:
        trans_list = translate_zh.translate("、".join(words)).split("、")
        for word in words:
            time.sleep(0.05)
            text = text.replace(word, translate_zh.translate(word))

    return text


def symbols_detect(sentence: str, symbols: set[str] = SYMBOLS) -> tuple[int, str]:
    index = -1
    for symbol in symbols:
        index = sentence.find(symbol)
        if index != -1:
            return index, symbol
    return index, ""
