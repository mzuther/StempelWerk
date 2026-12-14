#! /usr/bin/env python3

# ----------------------------------------------------------------------------
#
#  StempelWerk
#  ===========
#  Automatic code generation from Jinja2 templates
#
#  Copyright (c) 2020-2026 Martin Zuther (https://www.mzuther.de/)
#
#  Redistribution and use in source and binary forms, with or without
#  modification, are permitted provided that the following conditions
#  are met:
#
#  1. Redistributions of source code must retain the above copyright
#     notice, this list of conditions and the following disclaimer.
#
#  2. Redistributions in binary form must reproduce the above
#     copyright notice, this list of conditions and the following
#     disclaimer in the documentation and/or other materials provided
#     with the distribution.
#
#  3. Neither the name of the copyright holder nor the names of its
#     contributors may be used to endorse or promote products derived
#     from this software without specific prior written permission.
#
#  THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
#  "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
#  LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS
#  FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE
#  COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT,
#  INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
#  (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
#  SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION)
#  HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT,
#  STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
#  ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED
#  OF THE POSSIBILITY OF SUCH DAMAGE.
#
#  Thank you for using free software!
#
# ----------------------------------------------------------------------------

import argparse
import copy
import dataclasses
import datetime
import importlib
import math
import os
import pathlib
import sys
import typing

import herkules.Herkules as Herkules
import herkules.HerkulesTypes as HerkulesTypes
import jinja2
import yaml

from . import Types

__version__ = '1.2.0'


class StempelWerk:
    APPLICATION = 'StempelWerk'
    AUTHOR = 'Martin Zuther'
    DESCRIPTION = 'Automatic code generation from Jinja2 templates.'
    LICENSE = 'BSD 3-Clause License'

    APPLICATION_VERSION = f'{APPLICATION} v{__version__}'
    COPYRIGHT = f'{APPLICATION_VERSION:20} (c) 2020-2026 {AUTHOR}'

    # a lower verbosity value means less output on the console
    VERBOSITY_HIGH = 1
    VERBOSITY_NORMAL = 0
    VERBOSITY_LOW = -1
    VERBOSITY_VERY_LOW = -2

    @staticmethod
    def format_version(
        verbosity: Types.Verbosity = VERBOSITY_NORMAL,
    ) -> str:
        if verbosity < StempelWerk.VERBOSITY_NORMAL:  # pragma: no coverage
            return StempelWerk.APPLICATION_VERSION
        else:
            return (
                StempelWerk.COPYRIGHT
                + '\n'
                + f'Licensed under the {StempelWerk.LICENSE}'
            )

    @staticmethod
    def format_description(
        verbosity: Types.Verbosity = VERBOSITY_NORMAL,
    ) -> str:
        return (
            StempelWerk.format_version(verbosity)
            + '\n\n'
            + StempelWerk.DESCRIPTION
        )

    def _display_version(
        self,
        verbosity: Types.Verbosity = VERBOSITY_NORMAL,
    ) -> None:
        version_message = self.format_version(verbosity)

        print()
        if verbosity < self.VERBOSITY_NORMAL:  # pragma: no coverage
            print(version_message)
        else:
            for line in version_message.split('\n'):
                print(f'[ {line:<48} ]')
        print()

    # ---------------------------------------------------------------------

    class LinePrinter:
        def __init__(
            self,
            verbosity: Types.Verbosity,
        ):
            self.verbosity = verbosity

        def _print_context(
            self,
            context: str,
            message: str,
        ) -> None:
            if message:
                message = f'{context}: {message}'
            print(message)

        def error(
            self,
            message: str = '',
        ) -> None:
            self._print_context('ERROR', message)

        def debug(
            self,
            message: str = '',
        ) -> None:
            if (
                self.verbosity > StempelWerk.VERBOSITY_NORMAL
            ):  # pragma: no coverage
                self._print_context('DEBUG', message)

    # ---------------------------------------------------------------------

    # Auto-create settings class to write leaner code
    #
    # The "@dataclass" decorator creates a class, class members, and a
    # constructor with key-word parameters that have default values.
    #
    # In addition, this allows us to address settings with the more readable
    # membership operator ("settings.template_dir") instead of using dictionary
    # access ("settings['template_dir']").
    @dataclasses.dataclass
    class Settings:
        root_dir: str
        template_dir: str
        output_dir: str
        # ----------------------------------------
        included_file_names: list[str]
        stencil_dir_name: str = ''
        create_directories: bool = False
        # ----------------------------------------
        global_namespace: Types.JinjaNamespace = dataclasses.field(
            default_factory=dict
        )
        jinja_options: Types.JinjaOptions = dataclasses.field(
            default_factory=dict
        )

        jinja_extensions: Types.JinjaExtensions = dataclasses.field(
            default_factory=list
        )
        custom_modules: Types.CustomModules = dataclasses.field(
            default_factory=list
        )
        # ----------------------------------------
        last_run_file: str = '.last_run'
        marker_new_file: str = '### New file:'
        marker_content: str = '### Content:'
        newline: str | None = None

        @staticmethod
        def finalize_path(
            root_dir: pathlib.Path,
            original_path: str | pathlib.Path,
        ) -> pathlib.Path:
            new_path = root_dir / original_path

            return new_path.expanduser()

        def __post_init__(
            self,
        ) -> None:
            # root directory is relative to the current directory
            current_dir = pathlib.Path.cwd()

            self.root_dir_path = self.finalize_path(
                current_dir,
                self.root_dir,
            )

            # all other paths are relative to the root directory
            self.template_dir_path = self.finalize_path(
                self.root_dir_path,
                self.template_dir,
            )

            self.output_dir_path = self.finalize_path(
                self.root_dir_path,
                self.output_dir,
            )

            self.last_run_file_path = self.finalize_path(
                self.root_dir_path,
                self.last_run_file,
            )

        def __str__(
            self,
        ) -> str:
            collected_settings = []
            separator = ' '

            settings = [
                'root_dir',
                'template_dir',
                'output_dir',
                separator,
                'included_file_names',
                'stencil_dir_name',
                'create_directories',
                separator,
                'global_namespace',
                'jinja_options',
                'jinja_extensions',
                'custom_modules',
                separator,
                'last_run_file',
                'marker_new_file',
                'marker_content',
                'newline',
            ]

            for setting in settings:
                if setting == separator:
                    collected_settings.append(separator)
                    continue

                setting_name = f'{setting + ":":<20s}'
                setting_value = getattr(self, setting)

                if isinstance(setting_value, pathlib.Path):  # pragma: no cover
                    setting_value = os.path.abspath(setting_value)
                else:
                    setting_value = repr(setting_value)

                collected_settings.append(
                    f'{setting_name}  {setting_value}',
                )

            output = '\n'.join(collected_settings)
            return output

    # ---------------------------------------------------------------------

    # Template class for customizing the Jinja environment
    class CustomCodeTemplate:
        def __init__(
            self,
            copy_of_settings: 'StempelWerk.Settings',
            printer: 'StempelWerk.LinePrinter',
        ) -> None:
            # this is only a copy; changing this variable does *not* change the
            # settings of StempelWerk
            self.settings = copy_of_settings
            self.printer = printer

        def update_environment(
            self,
            jinja_environment: jinja2.environment.Environment,
        ) -> jinja2.environment.Environment:
            return jinja_environment

        def print_error(  # pragma: no coverage
            self,
            message: str = '',
        ) -> None:
            self.printer.error(message)

        def print_debug(
            self,
            message: str = '',
        ) -> None:
            self.printer.debug(message)

    # ---------------------------------------------------------------------

    class CommandLineParser:
        @property
        def parser(
            self,
        ) -> argparse.ArgumentParser:
            class HelpfulArgumentParser(argparse.ArgumentParser):
                def exit(
                    self,
                    status: int = 0,
                    message: str | None = None,
                ) -> typing.NoReturn:
                    if status:  # pragma: no branch
                        # display help on errors without showing usage message
                        # twice
                        help_message = self.format_help()
                        help_message = help_message.replace(
                            self.format_usage(),
                            '',
                        )
                        print(help_message, file=sys.stderr)

                    # resume default processing
                    super().exit(status, message)

            parser = HelpfulArgumentParser(
                description=StempelWerk.format_description(),
                formatter_class=argparse.RawDescriptionHelpFormatter,
            )

            parser.add_argument(
                '-V',
                '--version',
                action='version',
                version=StempelWerk.APPLICATION_VERSION,
            )

            parser.add_argument(
                '-m',
                '--only-modified',
                action='store_true',
                help='only process modified templates',
                dest='process_only_modified',
            )

            parser.add_argument(
                '-g',
                '--globals',
                action='store',
                help=(
                    'global variables as string (JSON) or path to file (YAML/JSON)'  # noqa: E501
                ),
                metavar='GLOBALS',
                dest='global_namespace',
            )

            verbosity_group = parser.add_mutually_exclusive_group()

            verbosity_group.add_argument(
                '-qq',
                '--ultraquiet',
                action='store_const',
                const=StempelWerk.VERBOSITY_VERY_LOW,
                default=StempelWerk.VERBOSITY_NORMAL,
                help='display minimal output',
                dest='verbosity',
            )

            verbosity_group.add_argument(
                '-q',
                '--quiet',
                action='store_const',
                const=StempelWerk.VERBOSITY_LOW,
                default=StempelWerk.VERBOSITY_NORMAL,
                help='display less output',
                dest='verbosity',
            )

            verbosity_group.add_argument(
                '-v',
                '--verbose',
                action='store_const',
                const=StempelWerk.VERBOSITY_HIGH,
                default=StempelWerk.VERBOSITY_NORMAL,
                help='display more output and include debug information',
                dest='verbosity',
            )

            parser.add_argument(
                'settings_file_path',
                help='application settings as path to file (YAML/JSON)',
                metavar='SETTINGS_FILE',
            )

            return parser

        process_only_modified: bool

        def __init__(
            self,
            command_line_arguments: list[str],
        ) -> None:
            cla_without_scriptname = command_line_arguments[1:]
            args = self.parser.parse_args(cla_without_scriptname)

            self.printer = StempelWerk.LinePrinter(args.verbosity)

            # all paths are relative to the root directory, except for the path
            # of the settings file, which is relative to the current working
            # directory
            settings_file_path = StempelWerk.Settings.finalize_path(
                pathlib.Path.cwd(),
                args.settings_file_path,
            )

            # parse settings file
            loaded_settings = self._load_yaml_file(
                file_path=settings_file_path,
            )

            # parse global variables for Jinja environment
            #
            # provide default global namespace
            if args.global_namespace is None:
                loaded_settings['global_namespace'] = {}
            else:
                found_suffix = ''.join(
                    args.global_namespace.rpartition('.')[1:3]
                )
                found_suffix = found_suffix.lower()

                # load YAML/JSON from file (YAML 1.2 is a strict superset of
                # JSON; see https://yaml.org/spec/1.2.2/#12-yaml-history)
                if found_suffix in ['.yaml', '.json']:
                    loaded_settings['global_namespace'] = self._load_yaml_file(
                        file_path=args.global_namespace,
                    )
                # parse formatted dictionary (YAML/JSON)
                else:
                    loaded_settings['global_namespace'] = (
                        self._load_yaml_string(
                            yaml_string=args.global_namespace,
                            data_origin='YAML/JSON string',
                        )
                    )

            # unpack application settings into class
            self.settings = StempelWerk.Settings(**loaded_settings)

            # store settings that may be overwritten at runtime separately
            self.process_only_modified = args.process_only_modified
            self.verbosity = args.verbosity

        def _load_yaml_file(
            self,
            file_path: str | pathlib.Path,
        ) -> typing.Any:
            try:
                # "yaml_file_path" may be a string, so convert it to a path
                file_path = pathlib.Path(file_path)
                file_name = f'"{file_path.name}"'

                yaml_string = file_path.read_text()
                parsed_yaml = self._load_yaml_string(
                    yaml_string=yaml_string,
                    data_origin=file_name,
                )

            except FileNotFoundError:
                self.printer.error(f'File {file_name} not found.')
                self.printer.error()
                exit(1)

            return parsed_yaml

        def _load_yaml_string(
            self,
            yaml_string: str,
            data_origin: str,
        ) -> typing.Any:
            try:
                parsed_yaml = yaml.safe_load(
                    stream=yaml_string,
                )

            except yaml.YAMLError as err:  # pragma: no cover
                self.printer.error(f'{data_origin} is broken:')
                self.printer.error(f'{err}')
                self.printer.error()
                exit(1)

            except TypeError as err:  # pragma: no cover
                self.printer.error(
                    f'Did you provide all settings in {data_origin}?'
                )
                self.printer.error(f'{err}')
                self.printer.error()

                # print traceback to help with debugging
                raise err

            return parsed_yaml

    # ---------------------------------------------------------------------

    def __init__(
        self,
        settings: Settings,
        verbosity: Types.Verbosity = VERBOSITY_NORMAL,
        _testing_autocreate_main_directories: bool = False,
    ) -> None:
        self.verbosity = verbosity
        self.printer = self.LinePrinter(self.verbosity)
        self._display_version(self.verbosity)

        self.printer.debug('Loading settings:')
        self.printer.debug(' ')

        self.settings = settings

        for setting in str(self.settings).splitlines():
            self.printer.debug(f'  {setting}')

        self.printer.debug(' ')
        self.printer.debug('Done.')
        self.printer.debug()

        self.newline_exceptions = {
            # ensure Batch files use Windows newlines, otherwise seemingly
            # random lines will be executed
            '.bat': '\r\n',
            '.ps1': '\r\n',
            '.sh': '\n',
        }

        # ease testing
        if _testing_autocreate_main_directories:
            self.settings.template_dir_path.mkdir(
                parents=True,
                exist_ok=True,
            )
            self.settings.output_dir_path.mkdir(
                parents=True,
                exist_ok=True,
            )
        # ease trouble shooting
        else:
            if not self.settings.template_dir_path.exists():
                self.printer.error(
                    f'template directory "{self.settings.template_dir_path}"'
                )
                self.printer.error('does not exist.')
                self.printer.error()
                exit(1)

            if not self.settings.output_dir_path.exists():
                self.printer.error(
                    f'output directory "{self.settings.output_dir_path}"'
                )
                self.printer.error('does not exist.')
                self.printer.error()
                exit(1)

    def create_environment(
        self,
    ) -> None:
        self.printer.debug('Loading templates ...')

        # NOTE: Jinja loads templates from sub-directories;
        # NOTE: stencils will also be included
        #
        # cache stencils and templates to improve performance; this loads
        # *every* template, and "render_all_templates()" decides which of
        # these will be processed
        template_loader = jinja2.FileSystemLoader(
            self.settings.template_dir_path,
            encoding='utf-8',
        )

        self.jinja_environment = jinja2.Environment(
            loader=template_loader,
            **self.settings.jinja_options,
        )

        # load Jinja extensions first so they can be used in custom modules
        self._load_jinja_extensions()
        self._execute_custom_modules()

        template_paths = self._get_templates()
        self._check_templates(template_paths)

        stencil_paths = self._get_stencils(template_paths)
        self._check_stencils(stencil_paths)

        self.printer.debug('Done.')
        self.printer.debug()

    def _get_templates(
        self,
    ) -> Types.TemplatePaths:
        template_paths = []

        for template_filename in self.jinja_environment.list_templates():
            template_path = Types.TemplatePath(template_filename)
            template_paths.append(template_path)

        return template_paths

    def _check_templates(
        self,
        template_paths: Types.TemplatePaths,
    ) -> None:
        if not template_paths:
            self.printer.error()
            self.printer.error('No templates found.')
            self.printer.error()
            exit(1)

    def _get_stencils(
        self,
        template_paths: Types.TemplatePaths,
    ) -> Types.TemplatePaths:
        stencil_paths = []

        for template_path in template_paths:
            if self.settings.stencil_dir_name in template_path.parts:
                stencil_paths.append(template_path)

        return stencil_paths

    def _check_stencils(
        self,
        stencil_paths: Types.TemplatePaths,
    ) -> None:
        if not self.settings.stencil_dir_name:
            return

        # check whether stencil directories contain any stencils
        if not stencil_paths:
            self.printer.error()
            self.printer.error('No stencils found.')
            self.printer.error()
            exit(1)

        # list all templates in cache
        if (
            self.verbosity > StempelWerk.VERBOSITY_NORMAL
        ):  # pragma: no coverage
            self.printer.debug(' ')
            self.printer.debug('Available stencils:')
            self.printer.debug(' ')

            for stencil_path in stencil_paths:
                self.printer.debug(f'  - {stencil_path}')

            self.printer.debug(' ')
            self.printer.debug(
                '  Use relative paths to access templates in sub-directories'
            )
            self.printer.debug('  (https://stackoverflow.com/a/9644828).')
            self.printer.debug(' ')

    def _load_jinja_extensions(
        self,
    ) -> None:
        if not self.settings.jinja_extensions:
            return

        self.printer.debug('Loading extensions:')
        self.printer.debug(' ')

        for extension in self.settings.jinja_extensions:
            self.printer.debug(f'  - {extension}')
            self.jinja_environment.add_extension(extension)

        self.printer.debug(' ')
        self.printer.debug('Done.')
        self.printer.debug()

    def _add_stempelwerk_helpers(
        self,
    ) -> None:
        # create a new file by inserting a special string into the output;
        # this allows you to create multiple files from a single template
        def start_new_file(
            filename: Types.ResultPath,
        ) -> str:
            result = f"""{self.settings.marker_new_file} {filename}
{self.settings.marker_content}
"""
            return result

        assert 'start_new_file' not in self.jinja_environment.filters
        self.jinja_environment.filters['start_new_file'] = start_new_file

    def _execute_custom_modules(
        self,
    ) -> None:
        self._add_stempelwerk_helpers()

        if not self.settings.custom_modules:
            return

        self.printer.debug('Appending root directory to module search path:')
        self.printer.debug(' ')

        # NOTE: "abspath" normalizes the path (seems to be required
        # NOTE  when loading modules), but may interfere with the
        # NOTE  interpretation of symlinks
        root_dir_module = os.path.abspath(self.settings.root_dir)

        self.printer.debug(f'  {root_dir_module}')
        self.printer.debug(' ')

        # allow loading modules from shell client
        sys.path.append(root_dir_module)

        self.printer.debug('Loading custom modules:')
        self.printer.debug(' ')

        for module_name in self.settings.custom_modules:
            self.printer.debug(f'  [ {module_name} ]')

            # import code as module
            module_spec = importlib.util.find_spec(module_name)
            assert module_spec is not None, (
                f'could not open custom module "{module_name}" (spec)'
            )

            imported_module = importlib.util.module_from_spec(module_spec)
            assert imported_module is not None, (
                f'could not open custom module "{module_name}" (module)'
            )

            module_loader = module_spec.loader
            assert module_loader is not None, (
                f'could not open custom module "{module_name}" (loader)'
            )

            # execute module its own namespace
            module_loader.exec_module(imported_module)

            # prevent changes to settings
            custom_code = imported_module.CustomCode(
                copy.deepcopy(self.settings),
                self.printer,
            )

            self.printer.debug('  - Updating environment ...')

            # execute custom code and store updated Jinja environment
            self.jinja_environment = custom_code.update_environment(
                self.jinja_environment
            )

            self.printer.debug('  - Done.')
            self.printer.debug(' ')

        self.printer.debug('Done.')
        self.printer.debug()

    def render_template(
        self,
        template_path: Types.TemplatePath,
        custom_global_namespace: Types.CustomNamespace | None = None,
    ) -> Types.FileCounts:
        relative_template_path = template_path.relative_to(
            self.settings.template_dir_path
        )

        if custom_global_namespace is None:
            custom_global_namespace = {}

        global_namespace = self._prepare_global_namespace(
            custom_global_namespace
        )

        # create environment automatically
        if not hasattr(self, 'jinja_environment'):
            self.create_environment()

        raw_content_of_multiple_files = self._render_content(
            relative_template_path,
            global_namespace,
        )

        # "run_results" contains number of processed and saved files
        run_results = self._save_content(
            raw_content_of_multiple_files,
        )

        return run_results

    def _prepare_global_namespace(
        self,
        custom_global_namespace: Types.CustomNamespace,
    ) -> Types.TemplateNamespace:
        # get default global variables
        global_namespace = self.settings.global_namespace

        # add custom global variables, overwriting existing entries
        #
        # this allows processing the same template in different ways without
        # creating a new instance of StempelWerk
        if custom_global_namespace:
            global_namespace.update(custom_global_namespace)

        # force users to explicitly mark global variables in code
        return {'globals': global_namespace}

    def _render_content(
        self,
        template_path: Types.TemplatePath,
        global_namespace: Types.TemplateNamespace,
    ) -> Types.RenderedContent:
        if self.verbosity >= self.VERBOSITY_LOW:  # pragma: no branch
            print(f'- {template_path}')

        # Jinja2 cannot handle Windows paths
        template_filename = template_path.as_posix()

        try:
            jinja_template = self.jinja_environment.get_template(
                template_filename,
                globals=global_namespace,
            )

            # the Jinja2 documentation suggests that applications should use
            # environment globals instead of (local) template context
            # (https://jinja.palletsprojects.com/en/3.1.x/api/#global-namespace)
            content_of_multiple_files = jinja_template.render()

        except (
            jinja2.exceptions.TemplateSyntaxError,
            jinja2.exceptions.TemplateAssertionError,
        ) as err:
            self.printer.error()

            if self.verbosity < self.VERBOSITY_LOW:  # pragma: no coverage
                self.printer.error()
                self.printer.error(f'in file "{template_filename}"')

            self.printer.error(f'{err.message} (line {err.lineno})')
            self.printer.error()

            # show full backtrace to simplify debugging templates
            raise err

        except Exception as err:
            if self.verbosity < self.VERBOSITY_LOW:  # pragma: no coverage
                self.printer.error()
                self.printer.error()
                self.printer.error(f'in file "{template_filename}"')

            self.printer.error()

            # show full backtrace to simplify debugging templates
            raise err

        return content_of_multiple_files

    def _save_content(
        self,
        raw_content_of_multiple_files: str,
    ) -> Types.FileCounts:
        # split content into multiple files
        split_contents = raw_content_of_multiple_files.split(
            self.settings.marker_new_file
        )

        # one template is being processed, no files saved yet
        file_counts = Types.FileCounts(
            processed_templates=1,
            saved_files=0,
        )

        for raw_content_of_single_file in split_contents:
            # content starts with "marker_new_file", so first string is empty
            # (or contains whitespace when a template is not well written)
            if not raw_content_of_single_file.strip():
                continue

            # "run_results" contains number of saved files
            run_results = self._save_single_file(
                raw_content_of_single_file,
            )

            # update number of saved files
            file_counts += run_results

        if self.verbosity >= self.VERBOSITY_NORMAL:  # pragma: no branch
            print()

        return file_counts

    def _save_single_file(
        self,
        raw_content: Types.RenderedContent,
    ) -> Types.FileCounts:
        output_file_name, processed_content = self._process_raw_content(
            raw_content
        )

        if self.verbosity >= self.VERBOSITY_NORMAL:  # pragma: no branch
            print(f'  - {output_file_name}')

        output_file_path = self.Settings.finalize_path(
            self.settings.output_dir_path,
            output_file_name,
        )

        self._create_output_directory(
            output_file_path,
        )

        # use default newline character unless there is an exception (such as
        # for Windows batch files)
        newline = self.newline_exceptions.get(
            output_file_path.suffix,
            self.settings.newline,
        )

        # Jinja2 encodes all strings in UTF-8
        output_file_path.write_text(
            processed_content,
            encoding='utf-8',
            newline=newline,
        )

        # templates are handled elsewhere, but a file was saved
        file_counts = Types.FileCounts(
            processed_templates=0,
            saved_files=1,
        )

        return file_counts

    def _process_raw_content(
        self,
        raw_content: Types.RenderedContent,
    ) -> tuple[str, Types.RenderedContent]:
        new_file_markers = raw_content.count(
            self.settings.marker_new_file,
        )
        content_markers = raw_content.count(
            self.settings.marker_content,
        )

        # catch problems with file separation markers early
        if new_file_markers != 0 or content_markers != 1:
            self.printer.error(
                'there was a problem with splitting the output into files,'
            )
            self.printer.error(
                'check "marker_new_file", "marker_content" and your templates.'
            )
            self.printer.error()
            exit(1)

        # extract name and content of output file
        output_file_name, processed_content = raw_content.split(
            self.settings.marker_content,
            1,
        )

        output_file_name = output_file_name.strip()
        processed_content = processed_content.lstrip()

        return output_file_name, processed_content

    def _create_output_directory(
        self,
        output_file_path: Types.ResultPath,
    ) -> None:
        output_directory = output_file_path.parent

        if output_directory.is_dir():
            return

        if self.settings.create_directories:
            output_directory.mkdir(parents=True)

            if self.verbosity >= self.VERBOSITY_NORMAL:  # pragma: no branch
                print(f'  - created directory "{output_directory}"')
        else:
            self.printer.error(f'directory "{output_directory}"')
            self.printer.error('does not exist.')
            self.printer.error()
            exit(1)

    def render_all_templates(
        self,
        process_only_modified: bool = False,
        custom_global_namespace: Types.CustomNamespace | None = None,
    ) -> Types.FileCounts:
        start_of_processing = datetime.datetime.now()

        template_filenames = self._find_templates(
            process_only_modified,
        )

        # nothing was processed yet
        file_counts = Types.FileCounts(
            processed_templates=0,
            saved_files=0,
        )

        for template_filename in template_filenames:
            # "run_results" contains number of processed and saved files
            run_results = self.render_template(
                template_filename,
                custom_global_namespace,
            )

            # update number of processed templates and saved files
            file_counts += run_results

            if self.verbosity < self.VERBOSITY_LOW:  # pragma: no coverage
                self._show_progress(
                    file_counts,
                    is_finished=False,
                )

        # only save time of current run and show statistics when files have
        # actually been processed
        if template_filenames:
            self._store_last_run(start_of_processing)
            self._display_statistics(
                start_of_processing,
                file_counts,
            )

        return file_counts

    def _show_progress(  # pragma: no coverage
        self,
        file_counts: Types.FileCounts,
        is_finished: bool,
    ) -> None:
        if is_finished:
            # finish last line
            remaining_dots = file_counts.processed_templates % 10
            print('.' * remaining_dots, end='')

            if (file_counts.processed_templates % 40) != 0:
                print()
        elif (file_counts.processed_templates % 40) == 0:
            print('..........', end='\n')
        elif (file_counts.processed_templates % 10) == 0:
            print('..........', end=' ')

    def _get_last_run(
        self,
    ) -> HerkulesTypes.ModificationTime:
        try:
            last_run_timestamp = self.settings.last_run_file_path.read_text()
            last_run_timestamp = last_run_timestamp.strip()

            return int(last_run_timestamp)
        except OSError:
            return None

    def _store_last_run(
        self,
        last_run: datetime.datetime,
    ) -> None:
        # convert datetime to UNIX time
        last_run_timestamp: HerkulesTypes.ModificationTime = (
            last_run.timestamp()
        )

        assert last_run_timestamp is not None

        # take care of file systems with inaccurate timestamps (Microsoft,
        # I mean you!) and other edge cases
        last_run_timestamp = math.floor(last_run_timestamp) - 2

        self.settings.last_run_file_path.write_text(
            str(last_run_timestamp),
        )

    def _display_statistics(
        self,
        start_of_processing: datetime.datetime,
        file_counts: Types.FileCounts,
    ) -> None:
        processing_time = datetime.datetime.now() - start_of_processing

        time_per_template = processing_time / file_counts.processed_templates
        time_per_file = processing_time / file_counts.saved_files

        self.printer.debug(f'Time per template file: {time_per_template}')
        self.printer.debug(f'Time per output file:   {time_per_file}')
        self.printer.debug()

        if self.verbosity < self.VERBOSITY_LOW:  # pragma: no coverage
            # finish last line
            self._show_progress(
                file_counts,
                is_finished=True,
            )

        if self.verbosity < self.VERBOSITY_NORMAL:  # pragma: no coverage
            print()
            print(
                f'{file_counts.processed_templates} =>',
                f'{file_counts.saved_files} in {processing_time}',
            )
            print()
        else:
            print(
                f'TOTAL: {file_counts.processed_templates} templates =>',
                f'{file_counts.saved_files} files in {processing_time}',
            )
            print()

    def _find_templates(
        self,
        process_only_modified: bool,
    ) -> HerkulesTypes.EntryListFlattened:
        herkules_selector: HerkulesTypes.Selector = {
            # do not render stencils
            'excluded_directory_names': [
                self.settings.stencil_dir_name,
            ],
            'excluded_file_names': [],
            'included_file_names': self.settings.included_file_names,
        }

        modified_since: HerkulesTypes.ModificationTime = None
        if process_only_modified:
            # get time of last run
            modified_since = self._get_last_run()

        # find matching files in template directory
        template_filenames = Herkules.herkules(
            self.settings.template_dir_path,
            selector=herkules_selector,
            modified_since=modified_since,
            relative_to_root=False,
            include_directories=False,
        )

        return template_filenames


def main_cli() -> None:  # pragma: no coverage
    command_line_arguments = sys.argv
    parsed_args = StempelWerk.CommandLineParser(command_line_arguments)

    sw = StempelWerk(parsed_args.settings, parsed_args.verbosity)

    # if you want to modify the global namespace programmatically, here is the
    # right place to do so; this will extend / overwrite the global variables
    # specified on the command line
    custom_global_namespace: Types.CustomNamespace = {}

    sw.render_all_templates(
        parsed_args.process_only_modified,
        custom_global_namespace,
    )


if __name__ == '__main__':  # pragma: no coverage
    main_cli()
