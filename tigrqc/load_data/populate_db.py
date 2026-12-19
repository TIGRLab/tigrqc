"""A placeholder script for actually loading data into the database from
the filesystem. (will be moved somewhere that can be called via api/GUI later)
"""
from typing import Any
from pathlib import Path

from tigrqc.models import (db, get_or_create, Timepoint, Attempt, Series,
                           Dataset, DatasetError, File, DatasetFile,
                           DatasetSubset, func, Project)
from .config_validators import (MatchedItem, test_build_nodes, test_sort_nodes,
                                read_source_dir, InvalidItem)
from .parsers import read_yaml
from tigrqc.exceptions import InvalidDataException

# Using ScopeTypes doesn't work. Literal doesn't work that way. Gotta clean
# that redundancy up.
SCOPES = ['dataset', 'timepoint', 'attempt', 'series']


def bids_test(dir_path: Path, strict=True):
    """This can be fully deleted. Just a shortcut.

    Take a bids directory of raw outputs and ingest them to database.
    """
    # Not needed when pulling config from the database
    # ns_conf_path = Path("../tmp_conf_files/name_config/bids.yaml")
    # ds_conf_path = Path("../tmp_conf_files/dataset_config/raw_bids.yaml")
    #
    # ns_contents = read_yaml(ns_conf_path)
    # ds_contents = read_yaml(ds_conf_path)
    #
    # ns_conf = NameScheme(**ns_contents)
    # ds_conf = DatasetConfig.load(ds_contents, ns_conf)
    dataset = db.session.get(Dataset, 1)

    # top_level, nested = test_sort_nodes(ds_conf)
    top_level, nested = test_sort_nodes(dataset.dataset_type.get_config())
    tree_conf = test_build_nodes(top_level, children=nested)

    # matches, fails = scan_data_dir(dir_path, tree_conf, strict=strict)
    matches, fails = read_source_dir(
        dataset.source_dir.path,
        tree_conf,
        strict=dataset.dataset_type.get_config().strict
    )

    # Run post processors
    by_scope = sort_by_scope(matches)
    post_procs = dataset.dataset_type.get_config().post_processors

    for processor in post_procs:
        # Filter out invalid items each time
        items = [
            item for item in by_scope[processor.scope]
            if item.state != 'invalid'
        ]
        # Modifies them in place. As long as .invalidate is called
        # errors will not be processed again. If error doesn't matter to
        # end user their post processor can just discard it.
        new_errors = processor.run(items)
        fails.extend(new_errors)

    # Clear errors that no longer exist on the filesystem
    for item in dataset.errors:
        if not item.full_path.exists():
            item.delete()

    # Report unrecognized top level files/dirs. List will be empty if
    # strict=False
    for item in fails:
        get_or_add_error(item.path, item.msg, dataset)

    for item in matches:
        add_discovered_item(item, dataset)


# def add_filesystem_item(
#         record: MatchedItem, dataset: Dataset, timepoint: Timepoint=None,
#         attempt: Attempt=None,
# ) -> None:
#     """Add a discovered item to the database with appropriate references.
#     """
#     if record.conf.scope == 'dataset':
#         file_record, _ = get_or_create(
#             db.session,
#             File,
#             source_dir_id=dataset.source_dir.id,
#             relative_path=item.path.relative_to(dataset.source_dir.path),
#         )

#         dataset_entry, _ = get_or_create(
#             db.session,
#             DatasetFile,
#             dataset_id=dataset.id,
#             source_dir_id=dataset.source_dir.id,
#             file_id=file_record.id,
#             other_fields={
#                 'label': item.conf.label,
#             },
#         )
#         return

#     if record.conf.scope == 'timepoint':
#         # If the site_id is wrong for the project it raises a NoResultFound
#         # exception... This _must_ be validated in advance against
#         # actual project configuration because invalid site means it
#         # must be in the database as an error not added here.
#         # -> Required fields (like subject_id) should also be validated
#         # before this point and defaults for things like 'num'/is_phantom
#         # should be populated before this point.
#         timepoint, _ = get_or_create(
#             db.session,
#             Timepoint,
#             project_id=dataset.project_id,
#             site_id=item.fields['site_id'],
#             subject_id=item.fields['subject_id'],
#             num=item.fields.get('tp_num', '01'),
#             other_fields={
#                 'is_phantom': item.fields.get('is_phantom', False),
#             },
#         )

#         timepoint_dir, created = get_or_create(
#             db.session,
#             DatasetSubset,
#             dataset_id=dataset.id,
#             timepoint_id=timepoint.id,
#             relative_path=item.path.relative_to(dataset.source_dir.path),
#         )
#         return

#     if record.conf.scope == 'attempt':
#         # attempt needs to be populated before this point, with default
#         # already populated (sigh)




# def update_db_contents(db, matches: list[MatchedItem]):
#     """Update the contents of a dataset.

#     db needs to have an app context.

#     ctx = app.app_context()
#     ctx.push()

#     can also do `flask shell` instead of ipython.
#     """
#     for item in matches:
#         if item.conf.scope == 'dataset':


# def mutate_results(
#         matches: list[MatchedItem], project: Project,
# ) -> tuple(list[MatchedItem], list[InvalidItem]):
#     """Modify the discovered files/dirs so its easier to add them to database.

#     This also adds some default values where missing and does some validation.

#     If project is omitted project IDs and site IDs will not be verified when
#     present (this may cause exceptions later...)
#     """
#     timepoint_field = 'tp_num'
#     attempt_field = 'attempt_num'
#     subject_field = 'subject_id'
#     pha_field = ''


#     results = []
#     errors = []
#     for item in matches:
#         if item.conf.scope == 'dataset':
#             results.append(item)
#             continue

#         entry = {}
#         if item.conf.scope == 'timepoint':
#             if 'tp_num' not in item.fields:
#                 # Assume default of '01'
#                 item.fields['tp_num'] = '01'

#             try:
#                 fix_project_fields(item, project)
#             except InvalidDataException as e:
#                 errors.append(
#                     path=item.path,
#                     msg=str(e),
#                 )
#                 continue

#             entry['timepoint'] = item

#             for child in item.children:
#                 if child.conf.scope == 'attempt':





def fix_project_fields(item: MatchedItem, project: Project) -> None:
    """Validate site and study if present (or set to defaults if not).

    Raises InvalidDataException if invalid values are given for these fields
    or sensible defaults can't be determined.
    """
    site_field = 'site_id'
    project_field = 'project_id'

    # Do site first, so we can get site-specific study code if one exists
    if site_field in item.fields:
        if item.fields[site_field] not in project.sites:
            raise InvalidDataException(
                f'Invalid site code "{item.fields[site_field]}" for '
                f'"{project}" used by file "{item.path}"'
            )
        site = project.sites[item.fields[site_field]]
    elif len(project.sites) == 1:
        # Only one site exists, assume it's the intended scan site.
        site = list(project.sites.values())[0]
        item.fields[site_field] = site.site_id
    else:
        raise InvalidDataException(
            f'Unable to determine scan site for file "{item.path}"'
        )

    if site.tag is None:
        # Just assume it belongs to this project. Nothing to validate.
        return

    if project_field not in item.fields:
        item.fields[project_field] = site.tag
    elif item.fields[project_field] != site.tag:
        raise InvalidDataException(
            f'Invalid project code "{item.fields[project_field]}", used by '
            f'file "{item.path}". Expected "{site.tag}" for this project and '
            'site combination.'
        )

    # Project tag matches expectation, no issues!
    return


def sort_by_scope(
        found_items: list[MatchedItem]
) -> dict[str, list[MatchedItem]]:
    """Sort all MatchedItems in the file tree by scope.
    """
    result = {scope: [] for scope in SCOPES}

    def recurse(item: MatchedItem):
        """Recursively add children by their scope.
        """
        if item.state == 'invalid':
            # Just in case an invalidated item slipped through.
            return

        result[item.scope].append(item)

        for child in item.children:
            recurse(child)

    for item in found_items:
        recurse(item)

    return result


def add_dataset_scope_item(
        item: MatchedItem, dataset: Dataset, **kwargs
) -> None:
    """Add a discovered item with scope == 'dataset' to the database.
    """
    if not item.path.is_file():
        raise InvalidDataException(
            f'Attempted to add dataset-scoped directory "{item.path}". All '
            'dataset-scoped items must be files.'
        )

    file_record = add_file(item, dataset)


def add_timepoint_scope_item(
        item: MatchedItem,
        dataset: Dataset,
        parent_dir: DatasetSubset | None = None,
        **kwargs,
) -> None:
    """Add a discovered item with scope 'timepoint' to the database.
    """
    timepoint, _ = get_or_add_timepoint(item, dataset)

    if item.path.is_file():
        new_file = add_file(item, dataset, owner=timepoint)
        return

    if parent_dir:
        subset = parent_dir
    else:
        subset = get_or_add_subset(item, dataset, owner=timepoint)
        subset.clear_old_errors()

    for error in item.errors:
        get_or_add_error(error.path, error.msg, dataset, subset=subset)

    for child in item.children:
        add_discovered_item(
            child,
            dataset,
            parent=timepoint,
            parent_dir=subset,
            limit_scope=['timepoint', 'attempt', 'series'],
        )


def add_attempt_scope_item(
        item: MatchedItem,
        dataset: Dataset,
        parent: Timepoint | None = None,
        parent_dir: DatasetSubset | None = None,
) -> None:
    """Add a discovered item with scope 'attempt' to the database.
    """
    if parent:
        timepoint = parent
    else:
        timepoint, _ = get_or_add_timepoint(item, dataset)

    attempt, _ = get_or_add_attempt(item, timepoint)

    if item.path.is_file():
        add_file(item, dataset, owner=attempt, parent_dir=parent_dir)
        return

    if parent_dir:
        # This is a directory and it was given a directory... we don't support
        # nesting like this, so ignore this and use its parent
        dataset_subset = parent_dir
    else:
        dataset_subset = get_or_add_subset(item, dataset, owner=attempt)
        dataset_subset.clear_old_errors()

    for error in item.errors:
        get_or_add_error(error.path, error.msg, dataset, subset=dataset_subset)

    for child in item.children:
        add_discovered_item(
            child,
            dataset,
            parent=attempt,
            parent_dir=dataset_subset,
            limit_scope=['attempt', 'series']
        )


def add_series_scope_item(
        item: MatchedItem,
        dataset: Dataset,
        parent: Timepoint | Attempt | None = None,
        parent_dir: DatasetSubset | None = None,
) -> None:
    """Add a series to the database with correct ownership.
    """
    if isinstance(parent, Attempt):
        attempt = parent
        timepoint = parent.timepoint
    elif isinstance(parent, Timepoint):
        timepoint = parent
        attempt, _ = get_or_add_attempt(item, timepoint)
    else:
        timepoint, _ = get_or_add_timepoint(item, dataset)
        attempt, _ = get_or_add_attempt(item, timepoint)

    try:
        series = item.fields['series']
        description = item.fields['description']
    except KeyError:
        raise InvalidDataException(
            f'Series cannot be created for "{item.path}". A required field '
            '("series" or "description") was not provided.'
        )

    series, _ = get_or_create(
        db.session,
        Series,
        attempt_id=attempt.id,
        num=series,
        other_fields={
            'description': description,
        }
    )

    if item.path.is_file():
        add_file(item, dataset, owner=series, parent_dir=parent_dir)
        return

    if parent_dir:
        # This is a DatasetSubset and one was already provided to hold
        # these files... Right now nested directories aren't supported so
        # ignore the directory and just attach children to current parent.
        dataset_subset = parent_dir
    else:
        dataset_subset = get_or_add_subset(item, dataset, owner=series)
        dataset_subset.clear_old_errors()

    for error in item.errors:
        get_or_add_error(error.path, error.msg, dataset, subset=dataset_subset)

    for child in item.children:
        add_discovered_item(
            child,
            dataset,
            parent=attempt,
            parent_dir=dataset_subset,
            limit_scope=['series']
        )


def add_file(
        item: MatchedItem,
        dataset: Dataset,
        owner: Timepoint | Attempt | Series | None = None,
        parent_dir: DatasetSubset | None = None,
) -> File:
    """Add a new file to a dataset in the database, with appropriate owner.
    """
    new_file, _ = get_or_create(
        db.session,
        File,
        source_dir_id=dataset.source_dir.id,
        relative_path=item.path.relative_to(dataset.source_dir.path),
    )

    other_fields = get_owner_ids(owner=owner)
    other_fields['label'] = item.conf.label

    if parent_dir:
        other_fields['dataset_subset_id'] = parent_dir.id

    dataset_entry, _ = get_or_create(
        db.session,
        DatasetFile,
        dataset_id=dataset.id,
        source_dir_id=dataset.source_dir.id,
        file_id=new_file.id,
        other_fields=other_fields,
    )

    return new_file


def get_or_add_subset(
        item: MatchedItem,
        dataset: Dataset,
        owner: Timepoint | Attempt | Series,
) -> DatasetSubset:
    """Add a dataset subset (a file grouping) to the database.
    """
    other_fields = get_owner_ids(owner=owner)
    other_fields['last_checked'] = func.now()

    dataset_subset, _ = get_or_create(
        db.session,
        DatasetSubset,
        dataset_id=dataset.id,
        relative_path=item.path.relative_to(dataset.source_dir.path),
        other_fields=other_fields,
    )
    return dataset_subset


def get_owner_ids(
        other_fields: dict[str, Any] | None = None,
        owner: Timepoint | Attempt | Series | None = None,
) -> dict[str, Any]:
    """Populate the 'other_fields' ownership info for DatasetFile/DatasetSubset
    """
    other_fields = other_fields or {}

    if isinstance(owner, Timepoint):
        other_fields['timepoint_id'] = owner.id
    elif isinstance(owner, Attempt):
        other_fields['attempt_id'] = owner.id
        other_fields['timepoint_id'] = owner.timepoint.id
    elif isinstance(owner, Series):
        other_fields['series_id'] = owner.id
        other_fields['attempt_id'] = owner.attempt.id
        other_fields['timepoint_id'] = owner.attempt.timepoint.id

    return other_fields


def get_or_add_timepoint(
        item: MatchedItem, dataset: Dataset
) -> tuple[Timepoint, bool]:
    """Add or retrieve a Timepoint from the database.

    Raises InvalidDataException if inadequate info is given to find/make a
    record or if invalid field values are given.
    """
    # Raises InvalidDataException if something is wrong with project/site
    # This will set the site ID if it wasn't already given.
    fix_project_fields(item, dataset.project)
    site_id = item.fields['site_id']

    # Need uniform / defined interface for phantom scan parsed fields
    if any(key.startswith('pha_') for key in item.fields):
        is_phantom = True
    else:
        is_phantom = False

    try:
        sub_id = item.fields['subject_id']
    except KeyError:
        raise InvalidDataException(
            'Creating a timepoint requires "subject_id" field to be defined. '
            f'"{item.path}" only provides fields "{item.fields.keys()}"'
        )

    # Set the timepoint number to default of  '01' if one wasn't given.
    num = item.fields.get('tp_num', '01')

    timepoint, created = get_or_create(
        db.session,
        Timepoint,
        project_id=dataset.project_id,
        site_id=site_id,
        subject_id=sub_id,
        num=num,
        other_fields={
            'is_phantom': is_phantom,
        },
    )

    return timepoint, created


def get_or_add_attempt(
        item: MatchedItem, timepoint: Timepoint
) -> tuple[Attempt, bool]:
    """Create a new attempt or retrieve the correct existing one.

    Raises InvalidDataException if insufficient info is given or fields are
    invalid.
    """
    if 'attempt_num' not in item.fields:
        if len(timepoint.attempts) > 1:
            # Not safe to assume it belongs to attempt '01'
            raise InvalidDataException(
                f'Unable to add file "{item.path}" to database. '
                'No attempt/repeat number found and multiple attempts '
                'exist for timepoint.'
            )
        num = '01'
    else:
        num = item.fields['attempt_num']

    try:
        return timepoint.attempts[num], False
    except KeyError:
        pass

    other_fields = {}

    if 'scan_date' in item.fields:
        other_fields['scan_date'] = item.fields['scan_date']

    return get_or_create(
        db.session,
        Attempt,
        timepoint_id=timepoint.id,
        num=num,
        other_fields=other_fields,
    )


def get_or_add_error(
    path: Path,
    msg: str,
    dataset: Dataset,
    subset: DatasetSubset | None = None,
) -> tuple[DatasetError, bool]:
    """Get or add an error to a dataset.
    """
    other_fields = {
        'error_message': msg
    }

    if subset:
        other_fields['dataset_subset_id'] = subset.id

    error, created = get_or_create(
        db.session,
        DatasetError,
        dataset_id=dataset.id,
        relative_path=path.relative_to(dataset.source_dir.path),
        other_fields=other_fields,
    )

    return error, created


## Do I even need this function / is it appropriate?
def update_errors(
    errors: list[InvalidItem],
    dataset: Dataset,
    parent_dir: DatasetSubset | None = None,
) -> None:
    """Add or remove errors based on current filesystem state.
    """
    if parent_dir:
        parent_dir.clear_old_errors()

    for error in errors:
        other_fields = {
            'error_message': error.msg,
        }

        if parent_dir:
            other_fields['dataset_subset_id'] = parent_dir.id

        get_or_create(
            db.session,
            DatasetError,
            dataset_id=dataset.id,
            relative_path=error.path.relative_to(dataset.source_dir.path),
            other_fields=other_fields,
        )


def add_discovered_item(
        item: MatchedItem,
        dataset: Dataset,
        parent: Timepoint | Attempt | Series | None = None,
        parent_dir: DatasetSubset | None = None,
        limit_scope: list[str] | None = None,
) -> None:
    """Add a found item to the database.
    """
    if item.state == 'invalid':
        # No work. Must have slipped through somehow.
        return

    if limit_scope and item.scope not in limit_scope:
        message = 'Invalid scope found when attempting to add item to dataset.'
        get_or_add_error(item.path, message, dataset)
        return

    try:
        HANDLERS[item.scope](
            item, dataset, parent=parent, parent_dir=parent_dir
        )
    except Exception as e:
        get_or_add_error(item.path, str(e), dataset, subset=parent_dir)



HANDLERS = {
    'dataset': add_dataset_scope_item,
    'timepoint': add_timepoint_scope_item,
    'attempt': add_attempt_scope_item,
    'series': add_series_scope_item,
}