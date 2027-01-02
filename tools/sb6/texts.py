"""The game's texts in every language: SB6 Unity's (assets/texts.json, made by tools/unity_texts.py from GameTextDatabase.cs) and the
ROM's own (MINE). t(class, name, language) / m(name, language): capitals. The language chosen: battery RAM, `MD_LANG` (asm/modes.asm)."""
import json
import os
import textwrap

from .rombuild import BuildError

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LANGS = ("en", "pt", "es")              # the numbers the ROM keeps
NAMES = ("ENGLISH", "PORTUGUÊS", "ESPAÑOL")
ACCENTS = "ÁÀÂÃÇÉÊÍÓÔÕÚÜÑ¿¡"
_DB = json.load(open(os.path.join(ROOT, "assets", "texts.json"), encoding="utf-8"))

MINE = {
    # Battle Mode's menus
    "WINS": ("BATTLES TO WIN", "VITÓRIAS", "VICTORIAS"),
    "COMLEVEL": ("COM LEVEL", "NÍVEL DO CPU", "NIVEL CPU"),
    "TIME": ("TIME LIMIT", "TEMPO LIMITE", "LÍMITE TIEMPO"),
    "REVENGE": ("REVENGE BOMBER", "VINGANÇA", "VENGANZA"),
    "NOLIMIT": ("NO LIMIT", "SEM LIMITE", "SIN LÍMITE"),
    "SUPER": ("SUPER", "SUPER", "SÚPER"),
    "TEAMRED": ("RED TEAM", "VERMELHO", "ROJO"),
    "TEAMBLUE": ("BLUE TEAM", "AZUL", "AZUL"),
    "NONE": ("NONE", "NENHUMA", "NINGUNA"),
    "HEART": ("1 HEART", "1 CORAÇÃO", "1 CORAZÓN"),
    "HEARTS": ("{0} HEARTS", "{0} CORAÇÕES", "{0} CORAZONES"),
    "BOMB": ("BOMB", "BOMBA", "BOMBA"), "FIRE": ("FIRE", "FOGO", "FUEGO"), "SKATE": ("SKATE", "PATINS", "PATINES"),
    "KICK": ("KICK", "CHUTE", "PATADA"), "RED GLOVE": ("RED GLOVE", "LUVA VERMELHA", "GUANTE ROJO"),
    "BLUE GLOVE": ("BLUE GLOVE", "LUVA AZUL", "GUANTE AZUL"), "PIERCE BOMB": ("PIERCE BOMB", "BOMBA PIERCE", "BOMBA PIERCE"),
    "CONTROL": ("CONTROL", "CONTROLE", "CONTROL"), "MAGNET BOMB": ("MAGNET BOMB", "BOMBA ÍMÃ", "BOMBA IMÁN"),
    "SEARCH BOMB": ("SEARCH BOMB", "BOMBA SEARCH", "BOMBA SEARCH"), "BOMB PASS": ("BOMB PASS", "PASSA BOMBA", "PASA BOMBAS"),
    "VEST": ("VEST", "COLETE", "CHALECO"), "HEARTITEM": ("HEART", "CORAÇÃO", "CORAZÓN"), "EGG": ("EGG", "OVO", "HUEVO"),
    "SKULL": ("SKULL", "CAVEIRA", "CALAVERA"),
    "MYSTAGE": ("MY STAGE {0}", "MINHA FASE {0}", "MI FASE {0}"),
    "FORBATTLE": ("FOR BATTLE MODE", "PARA MODO BATALHA", "PARA MODO BATALLA"),
    "FORNORMAL": ("FOR NORMAL GAME", "PARA JOGO NORMAL", "PARA JUEGO NORMAL"),
    "EMPTY": ("EMPTY", "VAZIO", "VACÍO"),
    "EDIT": ("EDIT", "EDITAR", "EDITAR"), "PLAY": ("PLAY", "JOGAR", "JUGAR"), "COPY": ("COPY", "COPIAR", "COPIAR"),
    "ERASE": ("ERASE", "APAGAR", "BORRAR"), "KEEPIT": ("KEEP IT", "MANTER", "CONSERVAR"), "ERASEIT": ("ERASE IT", "APAGAR", "BORRAR"),
    "STAGECREATOR": ("STAGE CREATOR", "CRIADOR DE FASES", "CREADOR DE FASES"),      # (Unity's StageText.cs)
}


def t(cls, name, lang, *args):
    """Unity's text, in capitals ({0} filled in)."""
    try:
        v = _DB[cls][lang][name]
    except KeyError:
        raise BuildError(f"texts: no {cls}.{name} in {lang!r}") from None
    up = lambda s: s.format(*args).upper().replace("’", "'")
    return [up(s) for s in v] if isinstance(v, list) else up(v)


def m(name, lang, *args):
    return MINE[name][LANGS.index(lang)].format(*args)


def wrap(s, width, lines):
    """Exactly `lines` lines of at most `width` letters."""
    out = textwrap.wrap(s, width)
    if len(out) > lines:
        raise BuildError(f"texts: {s!r} needs {len(out)} lines of {width}")
    return out + [""] * (lines - len(out))
