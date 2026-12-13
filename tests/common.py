import dataclasses
import difflib
import filecmp
import json
import pathlib
import shutil
import sys
import typing

import pytest
import yaml

from stempelwerk import Types
from stempelwerk.StempelWerk import StempelWerk

CustomConfig = dict[str, typing.Any]


@dataclasses.dataclass
class RunResults:
    counts: Types.FileCounts
    instance: StempelWerk
    configuration: CustomConfig


class TestCommon:
    def modify_file(
        self,
        config: CustomConfig,
        file_path: pathlib.Path,
    ) -> None:
        with file_path.open() as original_file:
            original_contents = original_file.readlines()

        # delete first line
        modified_contents = original_contents[1:]

        with file_path.open(mode='w') as modified_file:
            modified_file.writelines(modified_contents)

        # assert modification
        with pytest.raises(AssertionError):
            self.compare_directories(config)

    def update_file(
        self,
        input_path: pathlib.Path | str,
    ) -> None:
        output_path = pathlib.Path(
            str(input_path).replace('_updated', ''),
        )

        shutil.copyfile(input_path, output_path)

    # ------------------------------------------------------------------------

    def create_config(
        self,
        custom_config: CustomConfig,
        config_path: pathlib.Path,
        common_path_separator: bool = True,
    ) -> CustomConfig:
        config_path = pathlib.Path(config_path)

        config_type = config_path.suffix
        config_type = config_type.lower()

        # FIXME: do not force configuration type
        if config_type != '.yaml':
            config_type = '.json'

        root_dir = config_path.parent

        if common_path_separator:  # pragma: no branching
            root_dir_as_string = root_dir.as_posix()
        else:
            root_dir_as_string = str(root_dir)

        config: CustomConfig = {
            'root_dir': root_dir_as_string,
            'template_dir': '10-templates',
            'output_dir': '20-output',
            # ----------------------------------------
            'included_file_names': [
                '*.jinja',
            ],
            'stencil_dir_name': '',
            'create_directories': False,
            # ----------------------------------------
            'jinja_options': {
                'trim_blocks': True,
            },
            'jinja_extensions': [],
            'custom_modules': [],
            # ----------------------------------------
            'last_run_file': '.last_run',
            'marker_new_file': '### New file:',
            'marker_content': '### Content:',
            'newline': '\n',
        }

        # overwrite defaults with custom settings
        config.update(custom_config)

        if config_type == '.json':
            data_as_string = json.dumps(
                config,
                ensure_ascii=False,
                indent=2,
            )
        elif config_type == '.yaml':
            data_as_string = yaml.safe_dump(
                data=config,
            )
        else:
            raise NotImplementedError(
                f'configuration via {config_type.upper()} file not supported'
            )

        config_path.write_text(
            data_as_string,
        )

        # load and parse stored settings
        actual_contents = config_path.read_text()
        is_json_file = actual_contents.startswith('{')

        # ensure that we test the right thing
        if config_type == '.json':
            assert is_json_file
        else:
            assert not is_json_file

        actual_config = yaml.safe_load(
            stream=actual_contents,
        )

        return CustomConfig(
            actual_config,
        )

    def compare_directories(
        self,
        config: CustomConfig,
    ) -> None:
        root_dir = pathlib.Path(config['root_dir'])
        output_path = root_dir / config['output_dir']
        expected_base = root_dir / '30-expected'

        comparator = filecmp.dircmp(
            expected_base,
            output_path,
        )

        assert not comparator.left_only, (
            f'these files were not generated: {comparator.left_only}'
        )
        assert not comparator.right_only, (
            f'unexpected files were generated: {comparator.right_only}'
        )

        assert not comparator.common_funny, (
            f'could not process these files: {comparator.common_funny}'
        )
        assert not comparator.funny_files, (
            f'could not compare these files: {comparator.funny_files}'
        )

        if comparator.diff_files:
            # only print first differing file
            differing_file_path = comparator.diff_files[0]

            path_expected = expected_base / differing_file_path
            with path_expected.open() as expected_file:
                expected_contents = expected_file.readlines()

            path_actual = output_path / differing_file_path
            with path_actual.open() as actual_file:
                actual_contents = actual_file.readlines()

            diff_result = difflib.unified_diff(
                expected_contents,
                actual_contents,
                fromfile=str(path_expected),
                tofile=str(path_actual),
            )

            print('------------------------------------------------------')
            print()
            print('Difference between expected and actual output:')
            print()
            sys.stdout.writelines(diff_result)
            print()

            raise AssertionError('Found differing files.')

    # ------------------------------------------------------------------------

    def init_stempelwerk(
        self,
        config_path: pathlib.Path | None = None,
        global_namespace: str | None = None,
        process_only_modified: bool = False,
        autocreate_main_directories: bool = True,
    ) -> tuple[StempelWerk, StempelWerk.CommandLineParser]:
        script_path = sys.argv[0]
        command_line_arguments = [script_path]

        if global_namespace:
            command_line_arguments.append('--globals')
            command_line_arguments.append(global_namespace)

        if process_only_modified:
            command_line_arguments.append('--only-modified')

        # allow testing for missing configuration on command line
        if config_path:
            command_line_arguments.append(
                str(config_path),
            )

        parsed_args = StempelWerk.CommandLineParser(command_line_arguments)
        instance = StempelWerk(
            parsed_args.settings,
            parsed_args.verbosity,
            _testing_autocreate_main_directories=autocreate_main_directories,
        )

        return instance, parsed_args

    def run(
        self,
        config_path: pathlib.Path | None = None,
        global_namespace: str | None = None,
        process_only_modified: bool = False,
        autocreate_main_directories: bool = True,
    ) -> RunResults:
        stempelwerk_instance, parsed_args = self.init_stempelwerk(
            config_path,
            global_namespace,
            process_only_modified,
            autocreate_main_directories=autocreate_main_directories,
        )

        assert parsed_args.process_only_modified == process_only_modified

        file_counts = stempelwerk_instance.render_all_templates(
            process_only_modified,
        )

        # "run_results" contains number of processed and saved files
        run_results = RunResults(
            counts=file_counts,
            instance=stempelwerk_instance,
            configuration={},
        )

        return run_results

    def run_with_config(
        self,
        custom_config: CustomConfig,
        config_path: pathlib.Path,
        global_namespace: str | None = None,
    ) -> RunResults:
        config = self.create_config(
            custom_config,
            config_path,
        )

        print('Configuration:')
        print(
            json.dumps(
                config,
                ensure_ascii=False,
                indent=2,
            )
        )

        run_results = self.run(
            config_path,
            global_namespace,
        )

        run_results.configuration = config

        return run_results

    def run_and_compare(
        self,
        custom_config: CustomConfig,
        config_path: pathlib.Path,
        global_namespace: str | None = None,
    ) -> RunResults:
        run_results = self.run_with_config(
            custom_config,
            config_path,
            global_namespace,
        )

        assert run_results.configuration is not None

        self.compare_directories(
            run_results.configuration,
        )

        return run_results
