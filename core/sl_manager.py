
class SLManager:
    """
    Grammar Item অনুযায়ী globally sequential sl_id পরিচালনা করে।
    """

    @staticmethod
    def _validate_item_id(lessons_item_id):
        if (
            isinstance(lessons_item_id, bool)
            or not isinstance(lessons_item_id, int)
            or lessons_item_id <= 0
        ):
            raise ValueError("lessons_item_id অবশ্যই Positive Integer হতে হবে।")

    @staticmethod
    def _validate_sl_id(sl_id, index):
        if (
            isinstance(sl_id, bool)
            or not isinstance(sl_id, int)
            or sl_id <= 0
        ):
            raise ValueError(
                f"Row {index}: sl_id অবশ্যই Positive Integer হতে হবে।"
            )

    @staticmethod
    def get_next_sl_id(existing_rows, lessons_item_id):
        SLManager._validate_item_id(lessons_item_id)

        if not isinstance(existing_rows, list):
            raise ValueError("existing_rows অবশ্যই List হতে হবে।")

        sl_ids = []

        for index, row in enumerate(existing_rows, start=1):
            if not isinstance(row, dict):
                continue

            if row.get("lessons_item_id") != lessons_item_id:
                continue

            sl_id = row.get("sl_id")
            SLManager._validate_sl_id(sl_id, index)
            sl_ids.append(sl_id)

        return max(sl_ids, default=0) + 1

    @staticmethod
    def assign_sl_ids(
        new_rows,
        existing_rows,
        lessons_item_id
    ):
        SLManager._validate_item_id(lessons_item_id)

        if not isinstance(new_rows, list):
            raise ValueError("new_rows অবশ্যই List হতে হবে।")

        if not isinstance(existing_rows, list):
            raise ValueError("existing_rows অবশ্যই List হতে হবে।")

        next_sl_id = SLManager.get_next_sl_id(
            existing_rows,
            lessons_item_id
        )

        assigned_rows = []

        for index, row in enumerate(new_rows, start=1):
            if not isinstance(row, dict):
                raise ValueError(
                    f"New Row {index} Object হতে হবে।"
                )

            assigned = dict(row)
            assigned["lessons_item_id"] = lessons_item_id
            assigned["sl_id"] = next_sl_id

            assigned_rows.append(assigned)
            next_sl_id += 1

        return assigned_rows

    @staticmethod
    def validate_sl_ids(rows, require_start_at_one=True):
        """
        একই Grammar Item-এর sl_id Duplicate নয়
        এবং ধারাবাহিক কি না যাচাই করে।

        require_start_at_one=True:
            সম্পূর্ণ Dataset পরীক্ষা।

        require_start_at_one=False:
            আংশিক Generated File পরীক্ষা।
        """

        if not isinstance(rows, list):
            raise ValueError("Rows অবশ্যই List হতে হবে।")

        grouped = {}

        for index, row in enumerate(rows, start=1):
            if not isinstance(row, dict):
                raise ValueError(f"Row {index} Object নয়।")

            item_id = row.get("lessons_item_id")
            sl_id = row.get("sl_id")

            SLManager._validate_item_id(item_id)
            SLManager._validate_sl_id(sl_id, index)

            grouped.setdefault(item_id, []).append(sl_id)

        for item_id, sl_ids in grouped.items():
            sorted_ids = sorted(sl_ids)

            if len(sorted_ids) != len(set(sorted_ids)):
                raise ValueError(
                    f"Grammar Item {item_id}: Duplicate sl_id পাওয়া গেছে।"
                )

            if require_start_at_one:
                expected = list(range(1, len(sorted_ids) + 1))

                if sorted_ids != expected:
                    raise ValueError(
                        f"Grammar Item {item_id}: "
                        "sl_id 1 থেকে ধারাবাহিক নয়।"
                    )
            else:
                expected = list(
                    range(
                        sorted_ids[0],
                        sorted_ids[-1] + 1
                    )
                )

                if sorted_ids != expected:
                    raise ValueError(
                        f"Grammar Item {item_id}: "
                        "sl_id ধারাবাহিক নয়।"
                    )

        return True

