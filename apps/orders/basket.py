import uuid
from decimal import Decimal

from apps.catalogue.customise import InvalidAnswer, check_answers
from apps.catalogue.selectors import designs, variants_on_sale

from .photos import is_kept, photo_price
from .services import CouponRefused, Line, check_coupon, find_coupon, subtotal_of

MAX_QUANTITY = 20
MAX_LINES = 20


class Basket:
    """What this visitor means to buy, kept in their session. Prices are always read fresh."""

    def __init__(self, request):
        self.session = request.session

    @property
    def rows(self) -> list[dict]:
        return self.session.get("basket", [])

    @property
    def count(self) -> int:
        return sum(row["quantity"] for row in self.rows)

    def lines(self) -> list[Line]:
        variants = variants_on_sale().in_bulk([row["variant"] for row in self.rows])
        wanted = {row["design"] for row in self.rows if row.get("design")}
        library = {design.pk: design for design in designs().filter(pk__in=wanted)}
        extra = photo_price()
        lines = []
        for row in self.rows:
            variant = variants.get(row["variant"])
            design = library.get(row.get("design"))
            if not variant:
                continue
            if row.get("design") and not (
                design and design.fits(variant.product) and design.fits_size(variant)
            ):
                continue
            photo = row.get("photo", "")
            if photo and (extra is None or not is_kept(photo)):
                continue
            try:
                options = check_answers(design, row.get("answers", {})) if design else []
            except InvalidAnswer:
                continue
            lines.append(
                Line(
                    row["key"],
                    variant,
                    row["quantity"],
                    row["message"],
                    design,
                    options,
                    row.get("answers", {}),
                    photo,
                    extra if photo else Decimal(0),
                )
            )
        return lines

    def coupon(self, lines):
        """The discount code in use, if it still works. One that stops working is dropped."""
        code = self.session.get("coupon")
        if not code or not lines:
            return None
        found = find_coupon(code)
        try:
            check_coupon(found, subtotal_of(lines))
        except CouponRefused:
            return None
        return found

    def set_coupon(self, code):
        self.session["coupon"] = code.strip().upper()[:20]

    def prune(self) -> bool:
        """Drop what can no longer be bought. True if anything was dropped."""
        keys = {line.key for line in self.lines()}
        kept = [row for row in self.rows if row["key"] in keys]
        if len(kept) == len(self.rows):
            return False
        self._save(kept)
        return True

    def add(self, variant, quantity, message, design=None, answers=None, photo=""):
        if variant.is_slice:
            message, design, answers, photo = "", None, None, ""
        cake = {
            "variant": variant.pk,
            "message": message,
            "design": design.pk if design else None,
            "answers": answers or {},
        }
        if photo:
            cake["photo"] = photo
        rows = self.rows
        for row in rows:
            same = all(row.get(name) == value for name, value in cake.items())
            if same and row.get("photo", "") == photo:
                row["quantity"] = min(row["quantity"] + quantity, MAX_QUANTITY)
                break
        else:
            if len(rows) < MAX_LINES:
                rows = [*rows, {"key": uuid.uuid4().hex, "quantity": quantity, **cake}]
        self._save(rows)

    def set_quantity(self, key, quantity):
        rows = self.rows
        for row in rows:
            if row["key"] == key:
                row["quantity"] = quantity
        self._save([row for row in rows if row["quantity"]])

    def checkout_key(self) -> uuid.UUID:
        """One per purchase, so pressing the order button twice orders once."""
        if "checkout_key" not in self.session:
            self.session["checkout_key"] = str(uuid.uuid4())
        return uuid.UUID(self.session["checkout_key"])

    def clear(self):
        self._save([])
        self.session.pop("checkout_key", None)
        self.session.pop("coupon", None)

    def _save(self, rows):
        self.session["basket"] = rows


def basket(request):
    """Template context: the count shown in the header."""
    return {"basket_count": Basket(request).count if hasattr(request, "session") else 0}
