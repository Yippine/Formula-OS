"""讀取已翻譯且可用於無 context 比對的 PO msgid。"""

from babel.messages.pofile import PoFileError, read_po


def load_po_keys(path):
    with open(path, "rb") as file:
        try:
            catalog = read_po(file, abort_invalid=True)
        except PoFileError as error:
            raise ValueError("PO 格式無效") from error

    return {
        message.id
        for message in catalog
        if isinstance(message.id, str)
        and message.id
        and message.context is None
        and message.string
        and not message.fuzzy
    }
