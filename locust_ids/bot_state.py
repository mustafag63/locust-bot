from enum import Enum, auto


class BotState(Enum):
    HOME = auto()
    PRODUCTS = auto()
    PRODUCT_DETAIL = auto()
    ABOUT = auto()
    CONTACT = auto()
