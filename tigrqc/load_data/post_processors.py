"""Defines post-processors available to users during data import.
"""
# from typing import Callable
from dataclasses import dataclass
from collections import defaultdict
from collections.abc import Callable

# from tigrqc.load_data.config_validators import MatchedItem, InvalidItem


@dataclass
class PostProcessor:
    function: Callable
    allowed_scope: frozenset[str]


# def new_validate_bids_dir(
#     matches: list[dict], *, pass_sessions: bool = True,
# ):
#     """Validate that the sub-dir structure of a bids subject is valid under
#     the bids configuration. Report issues to the user.
#     """
#     subjects = group_by_keys(matches, ['subject'])

#     matches = []
#     fails = []
#     for subject, sub_dirs in subjects.items():
#         # These are dataset level files (no subject ID), no check needed
#         if subject == ('',):
#             matches.extend(sub_dirs)
#             continue

#         # Sort by whether or not a 'ses-XX' subdir exists.
#         sessions = []
#         data_types = []
#         for item in sub_dirs:
#             if 'session' in item.fields:
#                 sessions.append(item)
#             else:
#                 data_types.append(item)

#         if sessions and data_types:
#             # Don't mix sessions and data type dirs
#             if not pass_sessions:
#                 # Entire subject dir fails validation and gets reported.
#                 fails.append(
#                     InvalidItem(
#                         path=sessions[0].path.parent,
#                         msg=(
#                             'Invalid BIDS structure: Subject dir contains ',
#                             'a mix of session dirs and data type dirs.'
#                         )
#                     )
#                 )
#                 continue

#             # Otherwise, let session dirs proceed and report each data type dir
#             # individually as an error
#             matches.extend(sessions)
#             for data_dir in data_types:
#                 fails.append(
#                     InvalidItem(
#                         path=data_dir.path,
#                         msg=(
#                             'Invalid BIDS format: Data type dirs must be '
#                             'nested in a session dir when any session dir '
#                             'exists for the subject.'
#                         )
#                     )
#                 )
#         elif sessions:
#             matches.extend(sessions)
#         elif data_types:
#             # The 'sub-XXX' dir becomes the timepoint that gets saved to the
#             # database and contents combines as one entity
#             children = []
#             errors = []
#             for sub_dir in data_types:
#                 # Could validate file names/tp_num here if desired...
#                 children.extend(sub_dir.children)
#                 errors.extend(sub_dir.errors)

#             subject_dir = data_types[0].path.parent
#             tp_dir_conf = data_types[0].conf
#             fields = data_types[0].fields
#             del fields['data_type']

#             matches.append(
#                 MatchedItem(
#                     path=subject_dir,
#                     conf=tp_dir_conf,
#                     fields=fields,
#                     children=children,
#                     errors=errors,
#                 )
#             )

#     return matches, fails


# def validate_bids_dir_structure(
#         matches: list[dict], *, pass_sessions: bool = True
# ):
#     """Validate that the sub-directories in each subject dir matches the
#     bid convention. Report ones that don't and ensure correct directory
#     is used when optional session sub-dir is omitted.
#     """
#     subjects = group_by_keys(matches, ['subject'])

#     fails = []
#     matches = []
#     for subject in subjects:
#         subdirs = subjects[subject]
#         # Make sure 'data_type' dirs are only found if ses-XX dirs omitted
#         # Also, ensure parent dir is used if ses-XX dir wasn't used.
#         sessions = []
#         data_types = []
#         for subdir in subdirs:
#             if 'session' in subdir:
#                 sessions.append(subdir)
#             else:
#                 data_types.append(subdir)

#         if sessions and data_types:
#             if not pass_sessions:
#                 subject = sessions[0]['path'].parent
#                 fails.append(
#                     'Invalid BIDS structure: Subject contains a mix of '
#                     f'session dirs and data type dirs - {subject}'
#                 )
#             matches.extend(sessions)
#             for entry in data_types:
#                 fails.append(
#                     'Invalid bids format: Datatype folder found alongside '
#                     f'session dir(s) - {entry["path"]}'
#                 )
#         elif sessions:
#             matches.extend(sessions)
#         elif data_types:
#             # Only take the first one, and change its path to the parent dir
#             entry = data_types[0]
#             del entry['data_type']
#             entry['path'] = entry['path'].parent
#             matches.append(entry)
#     return matches, fails

def fix_split_series_nums(
        items: list['MatchedItem'],
) -> list['InvalidItem']:
    """Remove the '10' series num prefix dcm2niix adds when splitting files.

    This will not modify the actual source files, it only adjusts the
    value the database sees. If you prefer to have the split output
    files added to the database as fully separate series that is fine also.
    Just note that this may cause issues with integrations with XNAT and other
    services that are only aware of the source series by its original number.
    """

    normal_series = defaultdict(list)
    possible_split = []
    for series in items:
        if 'series' not in series.fields or 'description' not in series.fields:
            # Ignore files missing series num / description
            continue

        s_num = series.fields['series']

        if not s_num.startswith('10'):
            # Definitely not a split series, they always prefix '10'
            normal_series[s_num].append(series)
            continue

        if len(s_num) < 4:
            # Also safe. Split series nums are 1000 or greater.
            normal_series[s_num].append(series)
            continue

        possible_split.append(series)

    # After gathering all the normal series, validate if mutating the possible
    # split series number matches an existing normal series with same descr
    # (and attempt num if one is given). If not, it may just legitimately
    # start with '10', lol.
    for series in possible_split:

        mutated_num = series.fields['series'][2:]
        if mutated_num not in normal_series:
            # It doesn't seem to be split from anything. No changes needed.
            continue

        attempt = series.fields.get('attempt_num', '01')
        descr = series.fields['description']
        matches = []
        for orig_series in normal_series[mutated_num]:

            orig_attempt = orig_series.fields.get('attempt_num', '01')
            if orig_attempt != attempt:
                # Can't be split from this scan. Different attempts.
                continue

            if orig_series.fields['description'] != descr:
                # Not the same source scan, even if mutated num matches.
                continue

            matches.append(orig_series)

        if matches:
            # Found the source scan it split from. Update series num.
            series.fields['series'] = mutated_num

    # No way for this function to add InvalidItems but return the
    # empty error list for a uniform interface
    return []


def share_fields(
        items: list['MatchedItem'],
        *,
        field_names: list[str],
        source_label: str | None = None,
        group_by: list[str] = None,
) -> list['InvalidItem']:
    """Share one or more field values between found files.

    Works on files of any scope.

    'source_label' will use the given file label to identify which item
    per group to grab the values from.

    'group_by' optionally lets you break the items into subgroups. If not
    given, all files will be part of the same subgroup (i.e. the value will
    be found once and shared among all).

    You can use this, for example, to share fields read from a sidecar
    into all other files with the same file name (minus extension).
    """
    if group_by:
        grouped = group_by_keys(items, keys=group_by)
        groups = grouped.values()
    else:
        groups= [items]

    errors = []
    for subgroup in groups:
        if source_label:
            source = [
                item for item in subgroup
                if item.label == source_label
            ]
        else:
            source = subgroup

        error_messages = []
        for field in field_names:
            found_values = {
                item.fields[field]
                for item in source
                if field in item.fields
            }

            if len(found_values) > 1:
                error_messages.append(
                    f'Multiple different values found for field "{field}": '
                    f'{found_values}. Expected exactly 1 value to share '
                    'with file group.'
                )
                continue

            if len(found_values) == 0:
                error_messages.append(
                    f'Value not found for required field "{field}". Expected '
                    'exactly 1 value to share with file group.'
                )
                continue

            value = found_values.pop()
            for item in subgroup:
                item.fields[field] = value

        if error_messages:
            # If any errors exist all should be treated as InvalidItem
            # to report to end users.
            full_message = ";".join(error_messages)
            for item in subgroup:
                item.invalidate(full_message, errors)

    return errors


def group_by_keys(
        matches: list['MatchedItem'], keys: list[str]
) -> dict[str, list['MatchedItem']]:
    """Group a set of discovered files by a set of field names.

    e.g. ['subject', 'site_id'] to group all found files with the same subject
    name and site ID.
    """
    groups = defaultdict(list)
    for item in matches:
        group_key = tuple(item.fields.get(k, '') for k in keys)
        groups[group_key].append(item)
    return groups


# This should probably be collected programmatically, maybe add
# decorator or something to define scope. Or they can be
# stored/retrieved from the database. (just need to make it easier for installs
# to add new ones without modifying source code)
POST_PROCESSORS: dict[str, PostProcessor] = {
    # 'validate_bids_dir_structure': validate_bids_dir_structure,
    'fix_split_series_nums': PostProcessor(
        function=fix_split_series_nums,
        allowed_scope=frozenset({'series'}),
    ),
    'share_fields': PostProcessor(
        function=share_fields,
        allowed_scope=frozenset({'dataset', 'timepoint', 'attempt', 'series'})
    )
}
