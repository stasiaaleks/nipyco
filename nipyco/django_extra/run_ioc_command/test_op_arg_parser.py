import io
from typing import Annotated, Final, List, Optional, Union
from unittest.mock import Mock

import pytest

from nipyco.protocols.generic import IOperation

from .op_arg_parser import OperationArgumentParser


# Mock operations for testing
class SimpleOperation(IOperation):
    def execute(self, name: str, count: int) -> None:
        self.result = f"Processed {name} {count} times"


class OptionalOperation(IOperation):
    def execute(self, name: str, count: int = 10) -> None:
        self.result = f"Processed {name} {count} times"


class KeywordOnlyOperation(IOperation):
    def execute(self, name: str, *, format: str = "json") -> None:
        self.result = f"Processed {name} in {format} format"


class SequenceOperation(IOperation):
    def execute(self, files: List[str]) -> None:
        self.result = f"Processed {len(files)} files"


class OptionalSequenceOperation(IOperation):
    def execute(self, files: Optional[List[str]] = None) -> None:
        files = files or []
        self.result = f"Processed {len(files)} files"


class UnionOperation(IOperation):
    def execute(self, name: Optional[str] = None) -> None:
        self.result = f"Processed {name or 'default'}"


class OptionalIntOperation(IOperation):
    def execute(self, count: Optional[int] = None) -> None:
        self.result = f"Processed {count or 'default'}"


class ComplexUnionOperation(IOperation):
    def execute(self, value: Union[str, int]) -> None:
        self.result = f"Processed {value}"


class NoAnnotationOperation(IOperation):
    def execute(self, name, count=5):
        self.result = f"Processed {name} {count} times"


class EmptyOperation(IOperation):
    def execute(self) -> None:
        self.result = "Empty operation"


class MixedOperation(IOperation):
    def execute(
        self,
        name: str,
        count: int = 10,
        *,
        format: str = "json",
        tags: Optional[List[str]] = None,
    ) -> None:
        tags = tags or []
        self.result = (
            f"Processed {name} {count} times in {format} with {len(tags)} tags"
        )


class TestOperationArgumentParser:
    def test_simple_positional_arguments(self):
        # Arrange
        operation = SimpleOperation()
        parser = OperationArgumentParser(operation)
        args = ["test_name", "5"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == ["test_name", 5]
        assert parsed_kwargs == {}

    def test_optional_positional_arguments(self):
        # Arrange
        operation = OptionalOperation()
        parser = OperationArgumentParser(operation)
        args = ["test_name"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == ["test_name"]
        assert parsed_kwargs == {"count": 10}

    def test_optional_positional_arguments_with_value(self):
        # Arrange
        operation = OptionalOperation()
        parser = OperationArgumentParser(operation)
        args = ["test_name", "--count", "15"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == ["test_name"]
        assert parsed_kwargs == {"count": 15}

    def test_keyword_only_arguments(self):
        # Arrange
        operation = KeywordOnlyOperation()
        parser = OperationArgumentParser(operation)
        args = ["test_name", "--format", "xml"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == ["test_name"]
        assert parsed_kwargs == {"format": "xml"}

    def test_keyword_only_arguments_with_default(self):
        # Arrange
        operation = KeywordOnlyOperation()
        parser = OperationArgumentParser(operation)
        args = ["test_name"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == ["test_name"]
        assert parsed_kwargs == {"format": "json"}

    def test_sequence_type_arguments(self):
        # Arrange
        operation = SequenceOperation()
        parser = OperationArgumentParser(operation)
        args = ["file1.txt", "file2.txt", "file3.txt"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == ["file1.txt", "file2.txt", "file3.txt"]
        assert parsed_kwargs == {}

    def test_optional_sequence_type_arguments(self):
        # Arrange
        operation = OptionalSequenceOperation()
        parser = OperationArgumentParser(operation)
        args = ["--files", "file1.txt", "file2.txt"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == []
        assert parsed_kwargs == {"files": ["file1.txt", "file2.txt"]}

    def test_optional_sequence_empty(self):
        # Arrange
        operation = OptionalSequenceOperation()
        parser = OperationArgumentParser(operation)
        args = []

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == []
        assert parsed_kwargs == {"files": None}

    def test_union_type_optional_argument(self):
        # Arrange
        operation = UnionOperation()
        parser = OperationArgumentParser(operation)
        args = ["--name", "test_value"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == []
        assert parsed_kwargs == {"name": "test_value"}

    def test_union_type_with_default(self):
        # Arrange
        operation = UnionOperation()
        parser = OperationArgumentParser(operation)
        args = []

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == []
        assert parsed_kwargs == {"name": None}

    def test_complex_union_type_raises_error(self):
        # Arrange
        operation = ComplexUnionOperation()
        parser = OperationArgumentParser(operation)

        # Act & Assert
        with pytest.raises(
            ValueError, match="Union types with multiple non-None types are unsupported"
        ):
            parser.parse_args(["test"])

    def test_no_annotation_defaults_to_string(self):
        # Arrange
        operation = NoAnnotationOperation()
        parser = OperationArgumentParser(operation)
        args = ["test_name", "--count", "15"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == ["test_name"]
        assert parsed_kwargs == {
            "count": "15"
        }  # String, not int, because no annotation

    def test_empty_operation_signature(self):
        # Arrange
        operation = EmptyOperation()
        parser = OperationArgumentParser(operation)
        args = []

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == []
        assert parsed_kwargs == {}

    def test_mixed_argument_types(self):
        # Arrange
        operation = MixedOperation()
        parser = OperationArgumentParser(operation)
        args = [
            "test_name",
            "--count",
            "15",
            "--format",
            "xml",
            "--tags",
            "tag1",
            "tag2",
            "tag3",
        ]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == ["test_name"]
        assert parsed_kwargs == {
            "count": 15,
            "format": "xml",
            "tags": ["tag1", "tag2", "tag3"],
        }

    def test_mixed_arguments_with_defaults(self):
        # Arrange
        operation = MixedOperation()
        parser = OperationArgumentParser(operation)
        args = ["test_name"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == ["test_name"]
        assert parsed_kwargs == {"count": 10, "format": "json", "tags": None}

    def test_kebab_case_conversion(self):
        # Arrange
        class KebabOperation(IOperation):
            def execute(
                self, *, file_name: str = "test", output_format: str = "json"
            ) -> None:
                self.result = f"{file_name}.{output_format}"

        operation = KebabOperation()
        parser = OperationArgumentParser(operation)
        args = ["--file-name", "document", "--output-format", "xml"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == []
        assert parsed_kwargs == {"file_name": "document", "output_format": "xml"}

    def test_type_conversion_int(self):
        # Arrange
        class IntOperation(IOperation):
            def execute(self, count: int) -> None:
                self.result = f"Count: {count}"

        operation = IntOperation()
        parser = OperationArgumentParser(operation)
        args = ["42"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == [42]
        assert parsed_kwargs == {}
        assert isinstance(parsed_args[0], int)

    def test_type_conversion_int_with_default(self):
        # Arrange
        operation = OptionalIntOperation()
        parser = OperationArgumentParser(operation)
        args = ["--count", "42"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == []
        assert parsed_kwargs == {"count": 42}

    def test_type_conversion_float(self):
        # Arrange
        class FloatOperation(IOperation):
            def execute(self, value: float) -> None:
                self.result = f"Value: {value}"

        operation = FloatOperation()
        parser = OperationArgumentParser(operation)
        args = ["3.14"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == [3.14]
        assert parsed_kwargs == {}
        assert isinstance(parsed_args[0], float)

    def test_invalid_operation_signature(self):
        # Arrange
        invalid_operation = Mock(spec=IOperation)
        invalid_operation.execute = "not_a_method"
        parser = OperationArgumentParser(invalid_operation)

        # Act & Assert
        with pytest.raises(ValueError, match="Cannot inspect operation.execute method"):
            parser.parse_args([])

    def test_argument_parsing_error(self):
        # Arrange
        operation = SimpleOperation()
        parser = OperationArgumentParser(operation)
        args = ["--invalid-argument", "value"]

        # Act & Assert
        with pytest.raises(ValueError, match="Error parsing operation arguments"):
            parser.parse_args(args)

    def test_print_help_functionality(self):
        # Arrange
        operation = MixedOperation()
        parser = OperationArgumentParser(operation)

        # Act
        try:
            parser.print_help()
            help_worked = True
        except Exception:
            help_worked = False

        # Assert
        assert help_worked is True


class TestOperationArgumentAnnotation:
    def test_positional(self):
        description_text: Final[str] = "Some argument description"
        var_name: Final[str] = "name"

        class AnnotatedOperation(IOperation):
            def execute(self, name: Annotated[str, description_text]) -> None:
                self.result = f"Processed {name}"

        operation = AnnotatedOperation()
        parser = OperationArgumentParser(operation)
        args = ["test_value"]

        # Act
        with io.StringIO() as buffer:
            parser.print_help(buffer)
            help_text = buffer.getvalue()
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert var_name in help_text
        assert description_text in help_text

        # Assert
        assert parsed_args == ["test_value"]
        assert parsed_kwargs == {}

    def test_keyword_only(self):
        description_text: Final[str] = "Some argument description"
        var_name: Final[str] = "name"

        class AnnotatedOperation(IOperation):
            def execute(self, *, name: Annotated[str, description_text]) -> None:
                self.result = f"Processed {name}"

        operation = AnnotatedOperation()
        parser = OperationArgumentParser(operation)
        args = ["--name", "test_value"]

        # Act
        with io.StringIO() as buffer:
            parser.print_help(buffer)
            help_text = buffer.getvalue()
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert var_name in help_text
        assert description_text in help_text

        # Assert
        assert parsed_args == []
        assert parsed_kwargs == {"name": "test_value"}

    def test_multiple_annotations(self):
        descriptions = ["Some argument description", "Another description"]
        var_name: Final[str] = "name"

        class AnnotatedOperation(IOperation):
            def execute(self, name: Annotated[str, *descriptions]) -> None:
                self.result = f"Processed {name}"

        operation = AnnotatedOperation()
        parser = OperationArgumentParser(operation)
        args = ["test_value"]

        # Act
        with io.StringIO() as buffer:
            parser.print_help(buffer)
            help_text = buffer.getvalue()
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert var_name in help_text
        for description in descriptions:
            assert description in help_text

        # Assert
        assert parsed_args == ["test_value"]
        assert parsed_kwargs == {}


class TestBoolConversion:
    def test_false_to_store_true(self):
        # Arrange
        class BoolOperation(IOperation):
            def execute(self, *, flag: bool = False) -> None:
                self.result = f"Flag: {flag}"

        operation = BoolOperation()
        parser = OperationArgumentParser(operation)
        args = ["--flag"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == []
        assert parsed_kwargs == {"flag": True}
        assert isinstance(parsed_kwargs["flag"], bool)

    def test_default_store_true(self):
        # Arrange
        class BoolOperation(IOperation):
            def execute(self, *, flag: bool = True) -> None:
                self.result = f"Flag: {flag}"

        operation = BoolOperation()
        parser = OperationArgumentParser(operation)
        args = []

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == []
        assert parsed_kwargs == {"flag": True}
        assert isinstance(parsed_kwargs["flag"], bool)

    def test_true_to_store_false(self):
        # Arrange
        class BoolOperation(IOperation):
            def execute(self, *, flag: bool = True) -> None:
                self.result = f"Flag: {flag}"

        operation = BoolOperation()
        parser = OperationArgumentParser(operation)
        args = ["--flag"]

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == []
        assert parsed_kwargs == {"flag": False}
        assert isinstance(parsed_kwargs["flag"], bool)

    def test_default_store_false(self):
        # Arrange
        class BoolOperation(IOperation):
            def execute(self, *, flag: bool = False) -> None:
                self.result = f"Flag: {flag}"

        operation = BoolOperation()
        parser = OperationArgumentParser(operation)
        args = []

        # Act
        parsed_args, parsed_kwargs = parser.parse_args(args)

        # Assert
        assert parsed_args == []
        assert parsed_kwargs == {"flag": False}
        assert isinstance(parsed_kwargs["flag"], bool)
