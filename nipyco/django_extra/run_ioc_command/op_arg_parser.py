import argparse
import inspect
import textwrap
import typing
from typing import IO, Annotated, Any, Union, get_args, get_origin

from nipyco.protocols.generic import IOperation


class OperationArgumentParser:
    """Dynamic argument parser for IOperation instances.

    This class inspects an IOperation's execute method signature and automatically
    generates appropriate argparse arguments based on the method's parameters.
    It bridges the gap between command-line arguments and Python method signatures,
    enabling dynamic CLI interfaces for operations.

    The parser handles various parameter types including:
    - Required positional arguments
    - Optional arguments with defaults
    - Keyword-only arguments (prefixed with --)
    - Sequence types (List, Tuple) with nargs='*' or '+'
    - Union types, especially Optional[T] (Union[T, None])
    - Type conversions for basic types (int, float, str, bool)
    - Bool types are parsed as "store_true" or "store_false" depending on the
      default value.
    - Kebab-case to snake_case conversion (--file-name -> file_name)
    - Annotated parameters are supported and will be displayed in the help message.

    Parameters
    ----------
    operation : IOperation
        An instance of an operation that implements the IOperation protocol.
        The operation's execute method will be inspected to generate arguments.

    Methods
    -------
    parse_args(args: list[str]) -> tuple[list[str], dict[str, Any]]
        Parse command line arguments and return positional args and kwargs.
    print_help() -> None
        Print help message showing available arguments and their descriptions.

    Examples
    --------
    Basic usage with positional arguments:

    >>> class SimpleOp(IOperation):
    ...     def execute(self, name: str, count: int) -> None:
    ...         print(f"Processing {name} {count} times")
    >>> parser = OperationArgumentParser(SimpleOp())
    >>> args, kwargs = parser.parse_args(["test_file", "5"])
    >>> args, kwargs
    (['test_file', 5], {})

    Optional arguments with defaults:

    >>> class OptionalOp(IOperation):
    ...     def execute(self, name: str, count: int = 10) -> None:
    ...         print(f"Processing {name} {count} times")
    >>> parser = OperationArgumentParser(OptionalOp())
    >>> args, kwargs = parser.parse_args(["test_file", "--count", "20"])
    >>> args, kwargs
    (['test_file'], {'count': 20})

    Keyword-only arguments:

    >>> class KeywordOp(IOperation):
    ...     def execute(self, name: str, *, format: str = "json") -> None:
    ...         print(f"Processing {name} in {format} format")
    >>> parser = OperationArgumentParser(KeywordOp())
    >>> args, kwargs = parser.parse_args(["test_file", "--format", "xml"])
    >>> args, kwargs
    (['test_file'], {'format': 'xml'})

    Sequence types:

    >>> class SequenceOp(IOperation):
    ...     def execute(self, files: List[str]) -> None:
    ...         print(f"Processing {len(files)} files")
    >>> parser = OperationArgumentParser(SequenceOp())
    >>> args, kwargs = parser.parse_args(["file1.txt", "file2.txt", "file3.txt"])
    >>> args, kwargs
    (['file1.txt', 'file2.txt', 'file3.txt'], {})

    Optional/Union types:

    >>> class UnionOp(IOperation):
    ...     def execute(self, name: Optional[str] = None) -> None:
    ...         print(f"Processing {name or 'default'}")
    >>> parser = OperationArgumentParser(UnionOp())
    >>> args, kwargs = parser.parse_args(["--name", "custom"])
    >>> args, kwargs
    ([], {'name': 'custom'})

    Mixed argument types:

    >>> class MixedOp(IOperation):
    ...     def execute(self, name: str, count: int = 10, *,
    ...                 format: str = "json", tags: List[str] = None) -> None:
    ...         pass
    >>> parser = OperationArgumentParser(MixedOp())
    >>> args, kwargs = parser.parse_args([
    ...     "test_file", "--count", "15", "--format", "xml",
    ...     "--tags", "tag1", "tag2"
    ... ])
    >>> args, kwargs
    (['test_file'], {'count': 15, 'format': 'xml', 'tags': ['tag1', 'tag2']})

    Kebab-case conversion:

    >>> class KebabOp(IOperation):
    ...     def execute(self, *, file_name: str = "test") -> None:
    ...         pass
    >>> parser = OperationArgumentParser(KebabOp())
    >>> args, kwargs = parser.parse_args(["--file-name", "document.txt"])
    >>> args, kwargs
    ([], {'file_name': 'document.txt'})

    Bool types:

    >>> class BoolOp(IOperation):
    ...     def execute(self, *, flag: bool = False) -> None:
    ...         pass
    >>> parser = OperationArgumentParser(BoolOp())
    >>> args, kwargs = parser.parse_args(["--flag"])
    >>> args, kwargs
    ([], {'flag': True})
    >>> args, kwargs = parser.parse_args([])
    >>> args, kwargs
    ([], {'flag': False})

    Annotated parameters:

    >>> class AnnotatedOp(IOperation):
    ...     def execute(self, name: Annotated[str, "Some argument description"]) -> None:
    ...         pass
    >>> parser = OperationArgumentParser(AnnotatedOp())
    >>> args, kwargs = parser.parse_args(["test_value"])
    >>> args, kwargs
    (['test_value'], {})
    >>> with io.StringIO() as buffer:
    ...     parser.print_help(buffer)
    ...     help_text = buffer.getvalue()
    >>> "Some argument description" in help_text
    True

    Raises
    ------
    ValueError
        If the operation's execute method cannot be inspected, if Union types
        contain multiple non-None types, or if argument parsing fails.

    Notes
    -----
    - Complex Union types (e.g., Union[str, int]) are not supported and will
      raise a ValueError
    - Parameters without type annotations default to string type
    - The parser automatically handles argparse's SystemExit by converting
      it to ValueError for better integration with applications
    - Sequence types use nargs='*' for optional sequences and nargs='+' for
      required sequences
    """

    def __init__(
        self,
        operation: IOperation,
        prog: str | None = None,
        description: str | None = None,
    ):
        self.operation = operation
        self.prog = prog
        self.description = description

    def _is_sequence_type(self, annotation: type) -> bool:
        """Check if the type annotation represents a sequence type."""
        if annotation is None or annotation == inspect.Parameter.empty:
            return False

        # Handle Union types (including Optional[T] which is Union[T, None])
        annotation = self._handle_union_type(annotation)

        # Get the origin type (e.g., list from list[str])
        origin = get_origin(annotation)
        if origin is not None:
            annotation = origin

        # Check for common sequence types
        sequence_types = (list, tuple, typing.List, typing.Tuple)
        try:
            # Also check typing.Sequence
            if hasattr(typing, "Sequence"):
                sequence_types = sequence_types + (typing.Sequence,)
        except AttributeError:
            pass

        return annotation in sequence_types or (
            hasattr(annotation, "__origin__")
            and annotation.__origin__ in sequence_types
        )

    def _handle_union_type(self, annotation: type) -> type:
        """Handle Union types by filtering out None and validating single-type unions."""
        origin = get_origin(annotation)
        if origin is not Union:
            return annotation

        args = get_args(annotation)
        if not args:
            return annotation

        # Filter out None/NoneType from the union
        non_none_types = [arg for arg in args if arg is not type(None)]

        if len(non_none_types) == 0:
            # Union was only None, default to str
            return str
        elif len(non_none_types) == 1:
            # Single type after filtering None - return it
            return non_none_types[0]
        else:
            # Multiple non-None types - unsupported
            type_names = [getattr(t, "__name__", str(t)) for t in non_none_types]
            raise ValueError(
                f"Union types with multiple non-None types are unsupported. "
                f"Found Union with types: {', '.join(type_names)}"
            )

    def _get_parameter_type(self, param: inspect.Parameter) -> type:
        """Get the appropriate type for argparse from parameter annotation."""
        if param.annotation == inspect.Parameter.empty:
            return str  # Default to string if no annotation

        annotation = param.annotation

        # Handle Union types (including Optional[T] which is Union[T, None])
        annotation = self._handle_union_type(annotation)

        # Handle typing generics (e.g., List[str] -> str for individual elements)
        origin = get_origin(annotation)
        if origin is not None:
            args = get_args(annotation)
            if args:
                # For sequences, use the element type
                if self._is_sequence_type(annotation):
                    return args[0] if args[0] != type(None) else str  # noqa: E721

        # Handle basic types
        if annotation in (int, float, str, bool):
            return annotation

        # For complex types, default to string and let the operation handle conversion
        return str

    def _get_parameter_description(self, param: inspect.Parameter) -> str:
        """Get the description for a parameter."""
        if param.annotation == inspect.Parameter.empty:
            return ""

        annotation: Annotated = param.annotation
        metadata = getattr(annotation, "__metadata__", [])
        return "\n".join(metadata)

    def _make_parser(self) -> tuple[argparse.ArgumentParser, list[str], list[str]]:
        """
        Parse operation arguments using inspect to dynamically create argparse arguments
        based on the operation's execute method signature.
        """
        # Get the signature of the execute method
        try:
            sig = inspect.signature(self.operation.execute)
        except (AttributeError, ValueError, TypeError) as e:
            raise ValueError(f"Cannot inspect operation.execute method: {e}")

        # Create a new parser for operation-specific arguments
        op_parser = argparse.ArgumentParser(
            prog=self.prog or self.operation.__class__.__name__,
            add_help=False,
            formatter_class=argparse.RawDescriptionHelpFormatter,
            description=textwrap.dedent(self.description or ""),
        )

        # Track positional and keyword-only parameters
        positional_params = []
        keyword_only_params = []

        # Process each parameter in the signature
        for param_name, param in sig.parameters.items():
            # Skip *args and **kwargs
            if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
                continue

            # Determine if this is a keyword-only parameter
            is_keyword_only = param.kind == param.KEYWORD_ONLY

            # Get the parameter description
            param_description = self._get_parameter_description(param)

            # Get the parameter type
            param_type = self._get_parameter_type(param)

            # Determine if this is a sequence type
            is_sequence = self._is_sequence_type(param.annotation)

            # Check if parameter has a default value
            has_default = param.default != inspect.Parameter.empty

            # Prepare argument configuration
            arg_config: dict[str, Any] = {"type": param_type}
            if param_description:
                arg_config["help"] = param_description

            # Configure nargs for sequence types
            if is_sequence:
                arg_config["nargs"] = "*"

            # Configure default value if present
            if has_default:
                arg_config["default"] = param.default

            # Configure store_true/store_false for bool types
            if param_type is bool:
                arg_config["action"] = (
                    "store_true" if param.default is False else "store_false"
                )
                del arg_config["type"]

            # Add the argument to parser
            if is_keyword_only or has_default:
                # Keyword-only or optional arguments use --arg-name format
                arg_name = f"--{param_name.replace('_', '-')}"
                arg_config["dest"] = param_name
                op_parser.add_argument(arg_name, **arg_config)
                keyword_only_params.append(param_name)
            else:
                # Required positional arguments
                if is_sequence:
                    # For required sequence arguments, use nargs='+'
                    arg_config["nargs"] = "+"
                op_parser.add_argument(param_name, **arg_config)
                positional_params.append(param_name)

        return op_parser, positional_params, keyword_only_params

    def parse_args(self, args: list[str]) -> tuple[list[str], dict[str, Any]]:
        op_parser, positional_params, keyword_only_params = self._make_parser()

        # Parse the arguments
        try:
            parsed_args = op_parser.parse_args(args)
        except SystemExit as e:
            # argparse calls sys.exit on error, convert to our exception
            raise ValueError(f"Error parsing operation arguments: {e}")
        except Exception as e:
            raise ValueError(f"Error parsing operation arguments: {e}")

        # Convert parsed arguments to separate positional args and kwargs
        args = []
        kwargs = {}

        # Extract positional arguments in order
        for param_name in positional_params:
            value = getattr(parsed_args, param_name)
            if isinstance(value, list):
                args.extend(value)
            else:
                args.append(value)

        # Extract keyword arguments
        for param_name in keyword_only_params:
            if hasattr(parsed_args, param_name):
                value = getattr(parsed_args, param_name)
                # Only include in kwargs if it's not the default value or
                # if explicitly set
                kwargs[param_name] = value

        return args, kwargs

    def print_help(self, file: IO[str] | None = None) -> None:
        op_parser, _, _ = self._make_parser()
        op_parser.print_help(file)
