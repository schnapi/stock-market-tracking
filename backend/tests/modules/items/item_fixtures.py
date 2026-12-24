from sqlmodel import Session

from app.modules.items.models import Item, ItemCreate
from app.modules.items.service import create_item
from tests.helpers import random_lower_string
from tests.modules.users.user_fixtures import create_random_user


def create_random_item(db: Session) -> Item:
    user = create_random_user(db)
    owner_id = user.id
    assert owner_id is not None
    title = random_lower_string()
    description = random_lower_string()
    item_in = ItemCreate(title=title, description=description)
    return create_item(session=db, item_in=item_in, owner_id=owner_id)
