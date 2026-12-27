"""The world of finding: screens that are drawn here, so that the place and the name of everything on them is known.

A desktop window and a telephone, light and dark, in eleven written languages (Arabic is asked but not drawn: the letters would not join here). Every screen
holds buttons with a word, buttons with nothing but a sign, fields, lines of text, a list and a picture without any name. Three ways to ask for a thing:
by the word that is printed on it, by the same word in English on a screen of another language, and by what a sign stands for. Nothing is taken from a data set.

Not asked yet: a thing that is not there (the app gives no such answer) and a word that stands in two places."""
from __future__ import annotations

import json
import random
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

LANGUAGES = "en de es fr ja pt cs it ko nl zh".split()
ASKED_ONLY = "ar"
SIZES = {"desktop": (1280, 800), "phone": (420, 900)}
# English first, then in the order of LANGUAGES
WORDS = [row.split("|") for row in """Save|Speichern|Guardar|Enregistrer|保存|Salvar|Uložit|Salva|저장|Opslaan|保存
Cancel|Abbrechen|Cancelar|Annuler|キャンセル|Cancelar|Zrušit|Annulla|취소|Annuleren|取消
Sign in|Anmelden|Iniciar sesión|Se connecter|ログイン|Entrar|Přihlásit|Accedi|로그인|Inloggen|登录
Pay now|Jetzt bezahlen|Pagar ahora|Payer maintenant|今すぐ支払う|Pagar agora|Zaplatit|Paga ora|지금 결제|Nu betalen|立即付款
Send message|Nachricht senden|Enviar mensaje|Envoyer un message|メッセージを送信|Enviar mensagem|Odeslat zprávu|Invia messaggio|메시지 보내기|Bericht sturen|发送消息
Add address|Adresse hinzufügen|Añadir dirección|Ajouter une adresse|住所を追加|Adicionar endereço|Přidat adresu|Aggiungi indirizzo|주소 추가|Adres toevoegen|添加地址
Track parcel|Paket verfolgen|Rastrear paquete|Suivre le colis|荷物を追跡|Rastrear pacote|Sledovat zásilku|Traccia pacco|배송 조회|Pakket volgen|追踪包裹
Order history|Bestellverlauf|Historial de pedidos|Historique des commandes|注文履歴|Histórico de pedidos|Historie objednávek|Cronologia ordini|주문 내역|Bestelgeschiedenis|订单记录
Return item|Artikel zurückgeben|Devolver artículo|Retourner l'article|返品する|Devolver item|Vrátit zboží|Restituisci articolo|반품하기|Artikel retourneren|退货
Privacy|Datenschutz|Privacidad|Confidentialité|プライバシー|Privacidade|Soukromí|Privacy|개인정보|Privacybeleid|隐私""".splitlines()]
# the sign in Segoe MDL2 Assets, then what it stands for: English first, LANGUAGES, Arabic last
SIGNS = [(chr(int(code, 16)), names.split("|")) for code, names in (row.split(" ", 1) for row in """E721 search|suchen|buscar|rechercher|検索|pesquisar|hledat|cerca|검색|zoeken|搜索|بحث
E74D delete|löschen|eliminar|supprimer|削除|excluir|smazat|elimina|삭제|verwijderen|删除|حذف
E713 settings|Einstellungen|ajustes|paramètres|設定|configurações|nastavení|impostazioni|설정|instellingen|设置|الإعدادات
E749 print|drucken|imprimir|imprimer|印刷|imprimir|tisknout|stampa|인쇄|afdrukken|打印|طباعة
E80F home|Startseite|inicio|accueil|ホーム|início|domů|home|홈|startpagina|主页|الرئيسية
E715 mail|E-Mail|correo|courrier|メール|e-mail|pošta|posta|메일|e-mail|邮件|البريد
E787 calendar|Kalender|calendario|calendrier|カレンダー|calendário|kalendář|calendario|달력|agenda|日历|التقويم
E722 camera|Kamera|cámara|appareil photo|カメラ|câmera|fotoaparát|fotocamera|카메라|camera|相机|الكاميرا
E72E lock|Schloss|candado|cadenas|鍵|cadeado|zámek|lucchetto|자물쇠|slot|锁|قفل
E717 phone|Telefon|teléfono|téléphone|電話|telefone|telefon|telefono|전화|telefoon|电话|الهاتف
E720 microphone|Mikrofon|micrófono|microphone|マイク|microfone|mikrofon|microfono|마이크|microfoon|麦克风|ميكروفون
E7BF shopping cart|Einkaufswagen|carrito|panier|カート|carrinho|košík|carrello|장바구니|winkelwagen|购物车|عربة التسوق""".splitlines())]
FONTS = {"ja": "YuGothR.ttc", "ko": "malgun.ttf", "zh": "msyh.ttc"}
FOLDER = Path("C:/Windows/Fonts")
FILL = {"light": ((248, 249, 251), (255, 255, 255), (28, 30, 36), (206, 210, 218)), "dark": ((24, 26, 31), (38, 41, 48), (232, 234, 238), (74, 78, 88))}
INKS = [(36, 99, 235), (15, 118, 110), (185, 28, 28), (126, 34, 206), (194, 65, 12)]


def _font(language: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FOLDER / FONTS.get(language, "segoeui.ttf")), size)


def screen(language: str, kind: str, rng: random.Random) -> tuple[Image.Image, list[dict[str, Any]]]:
    """A picture and the things on it that have a name: what, its number, its box in points."""
    (w, h), tone = SIZES[kind], rng.choice(sorted(FILL))
    ground, card, ink, rim = FILL[tone]
    picture = Image.new("RGB", (w, h), ground)
    draw, at, things = ImageDraw.Draw(picture), LANGUAGES.index(language), []
    signs, words = rng.sample(range(len(SIGNS)), 5), rng.sample(range(len(WORDS)), 5)
    text = lambda n: WORDS[n][at]  # noqa: E731
    size = rng.choice([13, 14, 16]) if kind == "desktop" else rng.choice([15, 17])
    font, mark = _font(language, size), ImageFont.truetype(str(FOLDER / "segmdl2.ttf"), size + 5)

    def word(n: int, x: int, y: int, look: str) -> int:
        """A button, a tab or a line of a menu; how wide it became."""
        left, top, right, bottom = draw.textbbox((0, 0), text(n), font=font)
        wide, high = right - left + (28 if look == "button" else 12), size + 18
        colour = rng.choice(INKS)
        if look == "button":
            draw.rounded_rectangle((x, y, x + wide, y + high), radius=rng.choice([3, 8, high // 2]), fill=colour)
        draw.text((x + (wide - right + left) / 2 - left, y + (high - bottom + top) / 2 - top), text(n), fill="white" if look == "button" else ink, font=font)
        things.append({"what": "text", "n": n, "box": (x, y, x + wide, y + high)})
        return wide

    bar = 52 if kind == "desktop" else 60
    draw.rectangle((0, 0, w, bar), fill=card, outline=rim)
    x = w - 16
    for n in signs[:4 if kind == "desktop" else 3]:
        x -= size + 24
        draw.text((x + 8, bar // 2 - size // 2 - 3), SIGNS[n][0], fill=ink, font=mark)
        things.append({"what": "icon", "n": n, "box": (x, bar // 2 - size // 2 - 10, x + size + 20, bar // 2 + size // 2 + 10)})
    draw.ellipse((14, 12, 14 + bar - 24, bar - 12), fill=rng.choice(INKS))
    left = 0
    if kind == "desktop":
        left = 200
        draw.rectangle((0, bar, left, h), fill=card, outline=rim)
        for row, n in enumerate(words[:2]):
            word(n, 18, bar + 24 + row * 48, "line")
    # a picture without a name, and lines that say a number and nothing else
    top, edge = bar + 24, left + 20
    middle = edge + (w - left) // 3
    for row in range(top, top + 150):
        draw.line((edge, row, middle, row), fill=tuple((c * (row - top) // 150 + 60) % 256 for c in rng.choice(INKS)) if row % 9 == 0 else (120, 130 + (row - top) // 3, 150))
    for row in range(5):
        draw.text((middle + 20, top + row * 28), f"{rng.randrange(10**6, 10**7)}  ·  {rng.randrange(5, 900)}.{rng.randrange(10, 99)}", fill=ink, font=font)
    y = top + 180
    draw.rounded_rectangle((edge, y, w - 24, y + 40), radius=5, fill=card, outline=rim)
    y += 64
    for n in words[2:4] if kind == "desktop" else words[:3]:
        if kind == "desktop":
            edge += word(n, edge, y, "button") + 16
        else:
            word(n, edge, y, "button")
            y += size + 34
    y += 64 if kind == "desktop" else 12
    for row in range((h - y - 40) // 46):
        line = y + row * 46
        draw.line((left + 20, line + 40, w - 24, line + 40), fill=rim)
        draw.text((left + 28, line + 10), str(rng.randrange(10**8, 10**9)), fill=ink, font=font)
    if kind == "desktop":
        draw.text((w - 60, y + 8), SIGNS[signs[4]][0], fill=ink, font=mark)
        things.append({"what": "icon", "n": signs[4], "box": (w - 68, y + 1, w - 68 + size + 20, y + size + 21)})
    return picture, things


def items(folder: Path, seed: int, each: int = 2) -> list[dict[str, Any]]:
    """Draws the screens into the folder and returns the questions with their truth, as ``run_screens.py`` counts them."""
    out: list[dict[str, Any]] = []
    folder.mkdir(parents=True, exist_ok=True)
    for language in LANGUAGES:
        for kind, (w, h) in SIZES.items():
            for number in range(each):
                rng = random.Random(f"{seed} {language} {kind} {number}")
                picture, things = screen(language, kind, rng)
                name, at = f"{language}_{kind}_{number}.png", LANGUAGES.index(language)
                picture.save(folder / name)
                texts, icons = ([thing for thing in things if thing["what"] == what] for what in ("text", "icon"))
                rng.shuffle(texts)
                rng.shuffle(icons)
                asks = [("text", texts[0], WORDS[texts[0]["n"]][at]), ("icon", icons[0], SIGNS[icons[0]["n"]][1][at])]
                asks += [("other language", texts[1], WORDS[texts[1]["n"]][0])] if language != "en" else [("text", texts[1], WORDS[texts[1]["n"]][at])]
                asks += [("icon", icons[1], SIGNS[icons[1]["n"]][1][-1 if number % 2 else at])]
                for what, thing, say in asks:
                    box = [thing["box"][0] / w, thing["box"][1] / h, thing["box"][2] / w, thing["box"][3] / h]
                    out.append({"id": len(out), "img": name, "say": say, "box": box, "type": what, "source": f"{language} {kind}"})
    return out


def write(rows: Iterable[dict[str, Any]], file: Path) -> None:
    file.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
