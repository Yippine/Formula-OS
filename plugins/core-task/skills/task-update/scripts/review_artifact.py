"""辨識同一項的附件證據。判定只讀連結和檔名。"""
import re
from urllib.parse import unquote

_LINK = re.compile(r"\[([^\]\n]+)\]\((<[^>\n]+>|(?:[^()\s]|\([^()\n]*\))+)\)")
_POINTER = re.compile(r"[\w.-]+\s*[|｜]\s*[A-Za-z]*\d+(?:\s*[|｜]\s*[A-Z][\d.]*)?\s*")
_FOLDER = re.compile(r"https?://drive\.google\.com/drive/(?:u/\d+/)?folders/[\w-]+(?:[/?#].*)?$", re.I)
_DRIVE_FILE = re.compile(r"https?://drive\.google\.com/file/(?:u/\d+/)?d/[\w-]+(?:[/?#].*)?$", re.I)
_FILE_EXT = (r"mp4|mov|webm|mkv|m4v|avi|mp3|wav|m4a|aac|flac|ogg|opus|"
             r"png|jpe?g|gif|webp|avif|heic|tiff?|svg|bmp|"
             r"md|markdown|txt|pdf|docx?|odt|rtf|xlsx?|ods|csv|tsv|pptx?|odp|"
             r"html?|epub|srt|vtt")
_FILE_END = rf"\.(?:{_FILE_EXT})"
_FILENAME = re.compile(rf"(?<![\w.@/-])[\w-](?:[\w.-]|（[^（）\n]+）|\([^()\n]+\))*{_FILE_END}(?![\w/@-]|\.[\w.-])", re.I)
_PATH_FILE = re.compile(rf"[^/\\\r\n]+{_FILE_END}", re.I)
_LOCAL_PREFIX = re.compile(r"^(?:(?:[A-Za-z]:)?/[^/]|\.ai-core/)")
_WEB_ADDRESS = re.compile(r"(?:(?:[a-z][a-z0-9+.-]*://|www\.)[^\s，。；、<>]+|[\w.+-]+@[\w.-]+)", re.I)
_HTML_COMMENT = re.compile(r"<!--[\s\S]*?(?:-->|$)")


def _local_file(url):
    if not _LOCAL_PREFIX.match(url):
        return False
    # 先排除錨點與查詢字串，再解碼磁碟檔名。
    path = re.split(r"[?#]", url, maxsplit=1)[0]
    return bool(_PATH_FILE.fullmatch(unquote(path.rpartition("/")[2])))


def has_artifact(text):
    """Drive 檔案、本地媒體／文件、或 Drive 資料夾與同塊檔名。"""
    text = _HTML_COMMENT.sub(" ", text)
    links = [(m[1], m[2].strip("<>")) for m in _LINK.finditer(text) if not _POINTER.fullmatch(m[1])]
    urls = [url for _, url in links]
    if any(_DRIVE_FILE.fullmatch(url) or _local_file(url) for url in urls):
        return True
    if not any(_FOLDER.fullmatch(url) for url in urls):
        return False
    # 只讀可見名稱與文字，連結目的地中的網址或檔名不借來補資料夾。
    visible = "\n".join([_LINK.sub(" ", text), *(name for name, _ in links)])
    return bool(_FILENAME.search(_WEB_ADDRESS.sub(" ", visible)))
