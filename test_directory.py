"""
Тесты

Структура:
- TestContactValidation      — валидация контакта
- TestPhoneBookAdd           — добавление контакта
- TestPhoneBookGet            — получение контакта
- TestPhoneBookUpdate         — изменение контакта
- TestPhoneBookDelete        — удаление контакта
- TestPhoneBookSearch        — поиск по имени, телефону и id
- TestPersistence            — сохранение/загрузка PhoneBook
- TestJsonStorage             — работа с JSON-файлом
- TestController             — разные тесты контроллера
"""

import json
from unittest.mock import Mock, patch

import pytest



from controller.phone_book_controller import PhoneBookController
from exceptions import (
    ContactNotFoundError,
    InvalidNameError,
    InvalidPhoneError,
    PhoneBookError,
    PhoneBookStorageError,
)



from model.contact import Contact
from model.phone_book import PhoneBook
from model.storage import JsonStorage
from view.console_view import ConsoleView


# =====================================================================
#  Фикстуры
# =====================================================================

@pytest.fixture
def storage(tmp_path):
    """Хранилище, указывающее на временный файл."""
    return JsonStorage(tmp_path / "phone_book.json")


@pytest.fixture
def phone_book(storage):
    """Пустой справочник с временным хранилищем."""
    return PhoneBook(storage)


@pytest.fixture
def phone_book_with_contacts(phone_book):
    """Справочник с тремя контактами."""
    phone_book.add("Alice", "+1234567890")
    phone_book.add("Bob", "9876543210")
    phone_book.add("Charlie", "+4412345")
    phone_book.save()
    return phone_book


@pytest.fixture
def mock_view():
    return Mock(spec=ConsoleView)


@pytest.fixture
def controller(phone_book, mock_view):
    return PhoneBookController(phone_book, mock_view)


# =====================================================================
#  Contact: валидация и сериализация
# =====================================================================



class TestContactValidation:
    """Валидация полей контакта."""

    @pytest.mark.parametrize("phone", [
        "1234",
        "1234567890",
        "+1234",
        "+1234567890",
        "0000",
        "+999"
    ])
    def test_valid_phone(self, phone):
        c = Contact(id=1, name="Test", phone=phone)
        assert c.phone == phone

    @pytest.mark.parametrize("phone", [
        "",
        "123",
        "12",
        "1",
        "+1",
        "+",
        "abc",
        "1234a"
    ])
    def test_invalid_phone(self, phone):
        with pytest.raises(InvalidPhoneError):
            Contact(id=1, name="Test", phone=phone)

    @pytest.mark.parametrize("name", ["Alice", "Bob", "Иван", "A", "Contact 1"])
    def test_valid_name(self, name):
        c = Contact(id=1, name=name, phone="1234")
        assert c.name == name

    @pytest.mark.parametrize("name", ["", "   "])
    def test_invalid_name(self, name):
        with pytest.raises(InvalidNameError):
            Contact(id=1, name=name, phone="1234")

    def test_validate_phone_classmethod(self):
        assert Contact.validate_phone("1234") == "1234"
        with pytest.raises(InvalidPhoneError):
            Contact.validate_phone("12")

    def test_to_dict(self):
        c = Contact(id=1, name="Alice", phone="1234")
        assert c.to_dict() == {"name": "Alice", "phone": "1234"}

    def test_from_dict(self):
        c = Contact.from_dict(5, {"name": "Alice", "phone": "5974"})
        assert (c.id, c.name, c.phone) == (5, "Alice", "5974")



    def test_str_representation(self):
        c = Contact(id=7, name="Alice", phone="1234")
        s = str(c)
        assert "7" in s and "Alice" in s and "1234" in s


# =====================================================================
#  PhoneBook: добавление
# =====================================================================

class TestPhoneBookAdd:
    """Добавление контакта."""

    def test_add_returns_contact_with_id(self, phone_book):
        c = phone_book.add("Alice", "1234")
        assert c.id == 1
        assert c.name == "Alice"
        assert c.phone == "1234"

    def test_add_increments_id(self, phone_book):
        c1 = phone_book.add("Alice", "1234")
        c2 = phone_book.add("Bob", "5678")
        c3 = phone_book.add("Charlie", "9999")
        assert [c1.id, c2.id, c3.id] == [1, 2, 3]

    def test_add_invalid_name_raises(self, phone_book):
        with pytest.raises(InvalidNameError):
            phone_book.add("", "1234")

    def test_add_invalid_phone_raises(self, phone_book):
        with pytest.raises(InvalidPhoneError):
            phone_book.add("Alice", "12")



    def test_add_empty_contact_raises(self, phone_book):
        with pytest.raises(PhoneBookError):
            phone_book.add("", "")


# =====================================================================
#  PhoneBook: получение
# =====================================================================

class TestPhoneBookGet:
    """Получение контакта по id."""

    def test_get_existing(self, phone_book_with_contacts):
        c = phone_book_with_contacts.get(1)
        assert c.name == "Alice"

    def test_get_nonexistent_raises(self, phone_book):
        with pytest.raises(ContactNotFoundError):
            phone_book.get(999)


# =====================================================================
#  PhoneBook: изменение
# =====================================================================

class TestPhoneBookUpdate:
    """Изменение контакта."""

    def test_update_changes_fields(self, phone_book_with_contacts):
        updated = phone_book_with_contacts.update(1, "Alicia", "+999999")
        assert updated.name == "Alicia"
        assert updated.phone == "+999999"
        assert updated.id == 1
        assert phone_book_with_contacts.get(1).name == "Alicia"

    def test_update_nonexistent_raises(self, phone_book):
        with pytest.raises(ContactNotFoundError):
            phone_book.update(999, "Name", "1234")

    def test_update_invalid_name_raises(self, phone_book_with_contacts):
        with pytest.raises(InvalidNameError):
            phone_book_with_contacts.update(1, "", "1234")

    def test_update_invalid_phone_raises(self, phone_book_with_contacts):
        with pytest.raises(InvalidPhoneError):
            phone_book_with_contacts.update(1, "New", "12")


# =====================================================================
#  PhoneBook: удаление
# =====================================================================

class TestPhoneBookDelete:
    """Удаление контакта."""

    def test_delete_removes_contact(self, phone_book_with_contacts):
        removed = phone_book_with_contacts.delete(1)
        assert removed.id == 1
        with pytest.raises(ContactNotFoundError):
            phone_book_with_contacts.get(1)
        assert len(phone_book_with_contacts.all_contacts()) == 2

    def test_delete_nonexistent_raises(self, phone_book):
        with pytest.raises(ContactNotFoundError):
            phone_book.delete(999)

    def test_delete_by_wrong_id_raises(self, phone_book_with_contacts):
        with pytest.raises(ContactNotFoundError):
            phone_book_with_contacts.delete(100)


# =====================================================================
#  PhoneBook: поиск
# =====================================================================

class TestPhoneBookSearch:
    """Поиск по имени, телефону и id."""

    @pytest.mark.parametrize("query,expected_names", [
        ("Alice", ["Alice"]),
        ("Bob", ["Bob"]),
        ("Charlie", ["Charlie"]),
        ("+1234567890", ["Alice"])
    ])
    def test_search(self, phone_book_with_contacts, query, expected_names):
        results = phone_book_with_contacts.search(query)
        names = {c.name for c in results}
        assert names == set(expected_names)

    def test_search_empty_book(self, phone_book):
        assert phone_book.search("anything") == []

    def test_search_by_id(self, phone_book_with_contacts):
        results = phone_book_with_contacts.search("2")
        assert any(c.id == 2 for c in results)

    def test_search_returns_list(self, phone_book_with_contacts):
        assert isinstance(phone_book_with_contacts.search("Alice"), list)


# =====================================================================
#  Сохранение / загрузка PhoneBook
# =====================================================================

class TestPersistence:

    def test_save_and_load_roundtrip(self, storage):
        pb1 = PhoneBook(storage)
        pb1.add("Alice", "1234")
        pb1.add("Bob", "5678")
        pb1.save()

        pb2 = PhoneBook(storage)
        contacts = pb2.all_contacts()
        assert len(contacts) == 2
        assert {c.name for c in contacts} == {"Alice", "Bob"}

    def test_max_id_persists(self, storage):
        pb1 = PhoneBook(storage)
        for i in range(3):
            pb1.add(f"User{i}", "1234")
        pb1.save()

        pb2 = PhoneBook(storage)
        new_c = pb2.add("Dave", "0000")
        assert new_c.id == 4

    def test_load_missing_file_returns_empty(self, storage):
        pb = PhoneBook(storage)
        assert pb.all_contacts() == []

    def test_load_corrupt_file_returns_empty(self, tmp_path):
        path = tmp_path / "phone_book.json"
        path.write_text("not valid json", encoding="utf-8")
        pb = PhoneBook(JsonStorage(path))
        assert pb.all_contacts() == []

    def test_load_with_invalid_contact_data_raises(self, tmp_path):
        path = tmp_path / "bad.json"
        path.write_text(json.dumps({
            "contacts": {"1": {"name": "Alice", "phone": "12"}},
            "max_id": 1,
        }), encoding="utf-8")
        with pytest.raises(InvalidPhoneError):
            PhoneBook(JsonStorage(path))

    def test_saved_json_structure(self, storage):
        pb = PhoneBook(storage)
        pb.add("Alice", "1234")
        pb.save()
        raw = json.loads(storage.file_path.read_text(encoding="utf-8"))
        assert raw["max_id"] == 1
        assert "1" in raw["contacts"]
        assert raw["contacts"]["1"] == {"name": "Alice", "phone": "1234"}


# =====================================================================
#  JsonStorage
# =====================================================================

class TestJsonStorage:
    """Тесты низкоуровневого хранилища."""

    def test_load_missing_file(self, tmp_path):
        s = JsonStorage(tmp_path / "missing.json")
        assert s.load() == {"contacts": {}, "max_id": 0}

    def test_save_and_load(self, tmp_path):
        s = JsonStorage(tmp_path / "test.json")
        data = {"contacts": {"1": {"name": "A", "phone": "1234"}}, "max_id": 1}
        s.save(data)
        assert s.load() == data

    def test_load_corrupt_json_raises(self, tmp_path):
        p = tmp_path / "corrupt.json"
        p.write_text("not valid json {{{", encoding="utf-8")
        with pytest.raises(PhoneBookStorageError):
            JsonStorage(p).load()

    def test_load_non_dict_raises(self, tmp_path):
        p = tmp_path / "list.json"
        p.write_text("[1, 2, 3]", encoding="utf-8")
        with pytest.raises(PhoneBookStorageError):
            JsonStorage(p).load()

    def test_save_to_unwritable_path_raises(self, tmp_path):
        d = tmp_path / "dir"
        d.mkdir()
        with pytest.raises(PhoneBookStorageError):
            JsonStorage(d).save({"contacts": {}, "max_id": 0})



    def test_max_id_recalculated_from_contacts(self, tmp_path):
        p = tmp_path / "book.json"
        p.write_text(json.dumps({
            "contacts": {
                "5": {"name": "A", "phone": "1234"},
                "10": {"name": "B", "phone": "5678"},
            },
            "max_id": 0,
        }), encoding="utf-8")
        data = JsonStorage(p).load()
        assert data["max_id"] == 10

    def test_contacts_not_dict_handled(self, tmp_path):
        p = tmp_path / "book.json"
        p.write_text(json.dumps({
            "contacts": "not a dict",
            "max_id": 5,
        }), encoding="utf-8")
        data = JsonStorage(p).load()
        assert data["contacts"] == {}
        assert data["max_id"] == 5


# =====================================================================
#  Контроллер
# =====================================================================

class TestControllerReadPhone:
    """Чтение телефона через контроллер."""
    def test_valid_first_try(self, controller, mock_view):
        mock_view.ask_phone.return_value = "1234"
        assert controller._read_phone() == "1234"

    def test_exit_marker(self, controller, mock_view):
        mock_view.ask_phone.return_value = "#"
        assert controller._read_phone() is None

    def test_retry_after_invalid(self, controller, mock_view):
        mock_view.ask_phone.side_effect = ["12", "abc", "1234"]
        assert controller._read_phone() == "1234"
        assert mock_view.show_error.call_count == 2


class TestControllerShowAll:
    def test_show_all_calls_view(self, controller, mock_view, phone_book):
        phone_book.add("Alice", "1234")
        controller._show_all()
        mock_view.show_contacts.assert_called_once()
        args = mock_view.show_contacts.call_args[0][0]
        assert len(args) == 1


class TestControllerAdd:
    def test_add_contact_success(self, controller, mock_view, phone_book):
        mock_view.ask_name.return_value = "Alice"
        mock_view.ask_phone.return_value = "1234"
        controller._add()
        assert len(phone_book.all_contacts()) == 1
        mock_view.show_message.assert_called()

    def test_add_contact_cancelled(self, controller, mock_view, phone_book):
        mock_view.ask_name.return_value = "Alice"
        mock_view.ask_phone.return_value = "#"
        controller._add()
        assert len(phone_book.all_contacts()) == 0


class TestControllerSearch:
    def test_search_returns_matches(self, controller, mock_view, phone_book):
        phone_book.add("Alice", "1234")
        mock_view.ask_search.return_value = "Alice"
        controller._search()
        mock_view.show_contacts.assert_called_once()

    def test_search_exit_marker(self, controller, mock_view, phone_book):
        phone_book.add("Alice", "1234")
        mock_view.ask_search.return_value = "#"
        controller._search()
        mock_view.show_contacts.assert_not_called()


class TestControllerDelete:
    def test_delete_confirmed(self, controller, mock_view, phone_book):
        phone_book.add("Alice", "1234")
        mock_view.ask_id.return_value = "1"
        mock_view.ask_confirm_delete.return_value = "1"
        controller._delete()
        assert len(phone_book.all_contacts()) == 0

    def test_delete_cancelled(self, controller, mock_view, phone_book):
        phone_book.add("Alice", "1234")
        mock_view.ask_id.return_value = "1"
        mock_view.ask_confirm_delete.return_value = "0"
        controller._delete()
        assert len(phone_book.all_contacts()) == 1

    def test_delete_invalid_id(self, controller, mock_view, phone_book):
        mock_view.ask_id.return_value = "abc"
        controller._delete()
        mock_view.show_error.assert_called_once()

    def test_delete_nonexistent_id(self, controller, mock_view, phone_book):
        mock_view.ask_id.return_value = "999"
        with pytest.raises(ContactNotFoundError):
            controller._delete()


class TestControllerEdit:
    @patch("builtins.input", return_value="#")
    def test_edit_exit_without_change(self, _mock_input, controller, mock_view, phone_book):
        phone_book.add("Alice", "1234")
        mock_view.ask_id.return_value = "1"
        controller._edit()
        assert phone_book.get(1).name == "Alice"

    @patch("builtins.input", return_value="NewName")
    def test_edit_updates_contact(self, _mock_input, controller, mock_view, phone_book):
        phone_book.add("Alice", "1234")
        mock_view.ask_id.return_value = "1"
        mock_view.ask_phone.return_value = "5678"
        controller._edit()
        assert phone_book.get(1).name == "NewName"
        assert phone_book.get(1).phone == "5678"

    def test_edit_invalid_id(self, controller, mock_view, phone_book):
        mock_view.ask_id.return_value = "abc"
        controller._edit()
        mock_view.show_error.assert_called_once()