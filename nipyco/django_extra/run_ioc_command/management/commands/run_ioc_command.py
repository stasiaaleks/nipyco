import argparse
import bdb
import textwrap
from importlib import import_module
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from nipyco.protocols.generic import IOperation

from ...op_arg_parser import OperationArgumentParser


class Command(BaseCommand):
    help = textwrap.dedent("""\
Execute IoC container operations dynamically.

This command allows you to run operations defined in the project's IoC containers
from the command line. Operations must implement the IOperation protocol.

Usage:
    python manage.py run_ioc_command <module.callable_name> [args...] [--option=value]

The module path uses Python dot notation where the last part is the callable name.
For example: 'api.ioc_container.cmd.hello_world_operation'

Arguments are passed to the operation's execute() method as strings.
Options (keyword arguments) are also passed to execute() as keyword arguments.

Examples:
    python manage.py run_ioc_command api.ioc_container.cmd.hello_world_operation
    python manage.py run_ioc_command api.ioc_container.cmd.hello_world_operation John --greeting=Hello
    python manage.py run_ioc_command api.ioc_container.cmd.process_data input.txt --format=json --verbose

Requirements for operations:
    - Must implement IOperation protocol
    - Must have an execute(*args, **kwargs) method
    - Must be instantiable with no arguments
    """)

    requires_migrations_checks = True

    OP_NAME_ARG = "name"
    OP_ARGS_ARG = "operation_args"

    def create_parser(
        self, prog_name: str, subcommand: str, **kwargs: Any
    ) -> CommandParser:
        kwargs.pop("formatter_class", None)
        kwargs["formatter_class"] = argparse.RawDescriptionHelpFormatter
        return super().create_parser(prog_name, subcommand, **kwargs)

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(self.OP_NAME_ARG, type=str)
        parser.add_argument(self.OP_ARGS_ARG, nargs=argparse.REMAINDER)

    def handle(self, *__: Any, **options: Any) -> str | None:
        command_name = str(options.pop(self.OP_NAME_ARG))
        module_name, _, op_name = command_name.rpartition(".")

        try:
            module = import_module(module_name)
            op_callable = getattr(module, op_name)
            operation = op_callable()
        except Exception as e:
            raise ValueError(f"Error importing command {command_name!r}: {str(e)}")

        if not isinstance(operation, IOperation):
            raise ValueError(f"Command {command_name!r} is not an IOperation")

        unparsed_args = options.pop(self.OP_ARGS_ARG)

        op_parser = OperationArgumentParser(
            operation,
            prog=command_name,
            description=op_callable.__doc__,
        )
        if unparsed_args and unparsed_args[0] in ("-h", "--help"):
            op_parser.print_help()
            return None

        op_args, op_kwargs = op_parser.parse_args(unparsed_args)

        try:
            result = operation.execute(*op_args, **op_kwargs)
        except (KeyboardInterrupt, bdb.BdbQuit):
            self.stdout.write(
                self.style.ERROR(  # type: ignore[attr-defined]
                    f"Command {command_name!r} interrupted by user."
                )
            )
        except Exception as e:
            raise ValueError(f"Error executing command {command_name!r}: {str(e)}")
        else:
            self.stdout.write(
                self.style.SUCCESS(  # type: ignore[attr-defined]
                    f"Command {command_name!r} executed successfully"
                )
            )
            return result
