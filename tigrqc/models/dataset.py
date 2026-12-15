"""Database models and relations for individual data collections.
"""
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from sqlalchemy import (JSON, Boolean, CheckConstraint, DateTime, ForeignKey,
                        ForeignKeyConstraint, Integer, String,
                        UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tigrqc.extensions import db
from tigrqc.load_data.config_validators import DatasetConfig, NameScheme
from tigrqc.models.mixins import TableMixin
from tigrqc.models.types import PathType

if TYPE_CHECKING:
    from flask_sqlalchemy.model import Model

    from tigrqc.models import Project
else:
    Model = db.Model


class NameSchemeType(TableMixin, Model):
    """Describes name schemes that may be used by source dirs.
    """
    __tablename__ = 'name_scheme_types'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nickname: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        unique=True,
    )
    description: Mapped[str] = mapped_column(String(128))
    config: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    dataset_types: Mapped[list['DatasetType']] = relationship(
        'DatasetType',
        back_populates='name_scheme',
        cascade='all, delete-orphan',
        passive_deletes=True,
    )
    source_dirs: Mapped['SourceDir'] = relationship(
        'SourceDir',
        back_populates='name_scheme',
        cascade='all, delete-orphan',
        passive_deletes=True,
    )

    def get_config(self) -> NameScheme:
        """Get the pydantic validated/normalized config.
        """
        return NameScheme(**self.config)

    def __repr__(self):
        return f'<NameSchemeType {self.id}: {self.nickname}>'


class DatasetType(TableMixin, Model):
    """Describes how to read a type of dataset into the database.
    """
    __tablename__ = 'dataset_types'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name_scheme_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('name_scheme_types.id', ondelete='CASCADE'),
        nullable=False,
    )
    nickname: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        unique=True,
    )
    description: Mapped[str] = mapped_column(String(128))
    config: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    name_scheme: Mapped['NameSchemeType'] = relationship(
        'NameSchemeType',
        back_populates='dataset_types',
    )
    datasets: Mapped[list['Dataset']] = relationship(
        'Dataset',
        back_populates='dataset_type',
        cascade='all, delete-orphan',
        passive_deletes=True,
        overlaps='datasets, source_dir',
    )

    __table_args__ = (
        # logically redundant, but needed to create the overlapping
        # foreign key in Datasets table
        UniqueConstraint(
            'id',
            'name_scheme_id',
            name='uq_id_and_name_scheme_id_for_dataset_types',
        ),
    )

    def get_config(self) -> DatasetConfig:
        """Get the pydantic validated / normalized config.
        """
        return DatasetConfig.load(self.config, self.name_scheme.get_config())

    def __repr__(self):
        return f'<DatasetType {self.id}: {self.nickname}>'


class SourceDir(TableMixin, Model):
    """A directory that can be used by datasets.
    """
    __tablename__ = 'source_dirs'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name_scheme_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('name_scheme_types.id', ondelete='CASCADE'),
        nullable=False,
    )
    path: Mapped[Path] = mapped_column(PathType, nullable=False, unique=True)

    name_scheme: Mapped['NameSchemeType'] = relationship(
        'NameSchemeType',
        back_populates='source_dirs',
    )
    files: Mapped['File'] = relationship(
        'File',
        back_populates='source_dir',
        cascade='all, delete-orphan',
        passive_deletes=True,
    )
    datasets: Mapped[list['Dataset']] = relationship(
        'Dataset',
        back_populates='source_dir',
        cascade='all, delete-orphan',
        passive_deletes=True,
        overlaps='datasets, dataset_type',
    )

    __table_args__ = (
        # logically redundant, but needed to create the overlapping
        # foreign key in Datasets table
        UniqueConstraint(
            'id',
            'name_scheme_id',
            name='uq_id_and_name_scheme_id_for_source_dirs',
        ),
    )

    def __repr__(self):
        return f'<SourceDir {self.id}: {self.path}>'


class File(TableMixin, Model):
    """A file discovered within a dataset directory.

    The path should be relative to its parent source dir (in case the storage
    location is modified).
    """
    __tablename__ = 'files'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_dir_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('source_dirs.id', ondelete='CASCADE'),
        nullable=False,
    )
    relative_path: Mapped[Path] = mapped_column(
        PathType,
        nullable=False,
        unique=True,
    )

    source_dir: Mapped['SourceDir'] = relationship(
        'SourceDir',
        back_populates='files',
    )
    datasets: Mapped[list['DatasetFile']] = relationship(
        'DatasetFile',
        back_populates='file',
        overlaps='dataset, files',
    )

    __table_args__ = (
        # Logically redundant but needed for DatasetFile comp. ForeignKey
        UniqueConstraint(
            'id',
            'source_dir_id',
            name='uq_file_id_and_source_dir_id_for_files',
        ),
    )

    @property
    def full_path(self):
        """Return the absolute path to this file.
        """
        return self.source_dir.path / self.relative_path

    def __repr__(self):
        return f'<File {self.id}: {self.relative_path}>'


class Dataset(TableMixin, Model):
    """A collection of items read from a SourceDir based on a Config file.
    """
    __tablename__ = 'datasets'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_dir_id: Mapped[int] = mapped_column(Integer, nullable=False)
    name_scheme_id: Mapped[int] = mapped_column(Integer, nullable=False)
    dataset_type_id: Mapped[int] = mapped_column(Integer, nullable=False)
    project_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey('projects.id', ondelete='CASCADE'),
        nullable=False,
    )
    nickname: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(String(128))
    date_added: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),  # pylint: disable=not-callable
        nullable=False,
    )
    last_checked: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),  # pylint: disable=not-callable
        onupdate=func.now(),  # pylint: disable=not-callable
        nullable=False,
    )

    source_dir: Mapped['SourceDir'] = relationship(
        'SourceDir',
        back_populates='datasets',
        overlaps='datasets, dataset_type',
    )
    dataset_type: Mapped['DatasetType'] = relationship(
        'DatasetType',
        back_populates='datasets',
        overlaps='datasets, source_dir',
    )
    project: Mapped['Project'] = relationship(
        'Project',
        back_populates='datasets',
    )
    subsets: Mapped[list['DatasetSubset']] = relationship(
        'DatasetSubset',
        back_populates='dataset',
        cascade='all, delete-orphan',
        passive_deletes=True,
    )
    files: Mapped[list['DatasetFile']] = relationship(
        'DatasetFile',
        back_populates='dataset',
        cascade='all, delete-orphan',
        passive_deletes=True,
        overlaps='file, datasets, parent, children',
    )
    errors: Mapped[list['DatasetError']] = relationship(
        'DatasetError',
        back_populates='dataset',
        cascade='all, delete-orphan',
        passive_deletes=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ['source_dir_id', 'name_scheme_id'],
            ['source_dirs.id', 'source_dirs.name_scheme_id'],
            ondelete='CASCADE',
        ),
        ForeignKeyConstraint(
            ['dataset_type_id', 'name_scheme_id'],
            ['dataset_types.id', 'dataset_types.name_scheme_id'],
            ondelete='CASCADE',
        ),
        # logically redundant, but needed for DatasetFile comp. ForeignKey
        UniqueConstraint(
            'id',
            'source_dir_id',
            name='uq_dataset_id_and_source_dir_id_for_dataset',
        ),
        # No need to re-parse a source dir with the same dataset config
        UniqueConstraint(
            'source_dir_id',
            'dataset_type_id',
            name='uq_dataset_type_and_source_dir_for_dataset',
        ),
        UniqueConstraint(
            'project_id',
            'nickname',
            name='uq_project_id_and_nickname_for_dataset',
        ),
    )

    def __repr__(self):
        return f'<Dataset {self.id}: {self.nickname}>'


class DatasetSubset(TableMixin, Model):
    """A subset of files from a dataset.

    This is any collection of files from a dataset that should be logically
    grouped together (updated/deleted together), typically represents a
    timepoint.
    """
    __tablename__ = 'dataset_subsets'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('datasets.id', ondelete='CASCADE'),
        nullable=False,
    )
    # These f. keys indicate what 'owns' this subset of files. By default
    # a timepoint will, but an attempt or series may.
    timepoint_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('timepoints.id', ondelete='CASCADE'),
        nullable=False,
    )
    attempt_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    series_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    relative_path: Mapped[Path] = mapped_column(
        PathType,
        nullable=False,
    )
    date_added: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),  # pylint: disable=not-callable
        nullable=False,
    )
    last_checked: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),  # pylint: disable=not-callable
        onupdate=func.now(),  # pylint: disable=not-callable
        nullable=False,
    )

    dataset: Mapped['Dataset'] = relationship(
        'Dataset',
        back_populates='subsets',
    )
    children: Mapped[list['DatasetFile']] = relationship(
        'DatasetFile',
        back_populates='parent',
        foreign_keys='[DatasetFile.dataset_subset_id, DatasetFile.dataset_id]',
        cascade='all, delete-orphan',
        passive_deletes=True,
        overlaps='dataset, files, timepoint',
    )
    errors: Mapped[list['DatasetError']] = relationship(
        'DatasetError',
        back_populates='parent',
        cascade='all, delete-orphan',
        passive_deletes=True,
        overlaps='errors',
    )
    timepoint: Mapped['Timepoint'] = relationship(
        'Timepoint',
        back_populates='dataset_dirs',
    )
    attempt: Mapped['Attempt'] = relationship(
        'Attempt',
        back_populates='dataset_dirs',
        overlaps='timepoint',
    )
    series: Mapped['Series'] = relationship(
        'Series',
        back_populates='dataset_dirs',
        overlaps='timepoint, attempt',
    )

    __table_args__ = (
        # Logically redundant but needed for composite ForeignKey(s) on table
        UniqueConstraint(
            'id',
            'dataset_id',
            name='uq_dataset_subset_id_and_dataset_id_for_dataset_subsets',
        ),
        UniqueConstraint(
            'id',
            'timepoint_id',
            name='uq_dataset_subset_id_and_timepoint_id_for_dataset_subsets',
        ),
        # The same subdir shouldn't be duplicated per dataset, but also
        # can't require global uniqueness for relpath because it may be
        # as simple as 'sub-CMHXXXX' and reused in many source dirs.
        UniqueConstraint(
            'dataset_id',
            'relative_path',
            name='uq_dataset_id_rel_path_per_dataset_subset',
        ),
        ForeignKeyConstraint(
            ['attempt_id', 'timepoint_id'],
            ['attempts.id', 'attempts.timepoint_id'],
            ondelete='CASCADE',
        ),
        ForeignKeyConstraint(
            ['series_id', 'attempt_id'],
            ['series.id', 'series.attempt_id'],
            ondelete='CASCADE',
        ),
        # Ensure attempt foreign key is set if series is
        CheckConstraint(
            'series_id IS NULL OR attempt_id IS NOT NULL',
            name='ch_dataset_subset_requires_attempt_if_owned_by_series',
        ),
    )

    @property
    def full_path(self):
        """Return the absolute path to the subdir representing the subset.
        """
        return self.dataset.source_dir.path / self.relative_path

    def clear_old_errors(self):
        """Remove error messages for files that no longer exist.
        """
        for error in self.errors:
            if not error.full_path.exists():
                error.delete()

    def __repr__(self):
        return f'<DatasetSubset {self.id}: {self.relative_path}>'


class DatasetFile(TableMixin, Model):
    """Files (and their labels) belonging to a dataset.

    The main role of this table is to associate a File with a Dataset, apply
    a label that describes the role it plays in the dataset/what it is, and
    optionally group it into sub-collections (like a subdir of subject files)
    that can be handled or refreshed independently of the whole dataset.

    It also indicates 'ownership' of a file. A file may 'belong' to an entire
    project, a timepoint, an attempt, or a series. If not linked to a specific
    item in a project, then the file is assumed to belong to the project.
    """
    __tablename__ = 'dataset_files'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(Integer, nullable=False)
    source_dir_id: Mapped[int] = mapped_column(Integer, nullable=False)
    file_id: Mapped[int] = mapped_column(Integer, nullable=False)
    dataset_subset_id: Mapped[int] = mapped_column(Integer, nullable=True)
    # These foreign keys indicate ownership. If none are set the file is
    # 'owned' globally by the project.
    timepoint_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey('timepoints.id', ondelete='CASCADE'),
        nullable=True,
    )
    attempt_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    series_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    date_added: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),  # pylint: disable=not-callable
        nullable=False,
    )
    label: Mapped[str] = mapped_column(String(24), nullable=False)

    dataset: Mapped['Dataset'] = relationship(
        'Dataset',
        back_populates='files',
        overlaps='file, parent, datasets, children',
    )
    file: Mapped['File'] = relationship(
        'File',
        back_populates='datasets',
        overlaps='dataset, files',
    )
    parent: Mapped['DatasetSubset'] = relationship(
        'DatasetSubset',
        back_populates='children',
        foreign_keys=[dataset_subset_id, dataset_id],
        overlaps='dataset, files, timepoint',
    )
    timepoint: Mapped['Timepoint'] = relationship(
        'Timepoint',
        back_populates='dataset_files',
    )
    attempt: Mapped['Attempt'] = relationship(
        'Attempt',
        back_populates='dataset_files',
        overlaps='timepoint',
    )
    series: Mapped['Series'] = relationship(
        'Series',
        back_populates='dataset_files',
        overlaps='timepoint, attempt',
    )

    __table_args__ = (
        UniqueConstraint(
            'dataset_id',
            'file_id',
            name='uq_file_id_and_dataset_id_in_dataset_files',
        ),
        ForeignKeyConstraint(
            ['dataset_id', 'source_dir_id'],
            ['datasets.id', 'datasets.source_dir_id'],
            ondelete='CASCADE',
        ),
        ForeignKeyConstraint(
            ['file_id', 'source_dir_id'],
            ['files.id', 'files.source_dir_id'],
            ondelete='CASCADE',
        ),
        ForeignKeyConstraint(
            ['dataset_subset_id', 'dataset_id'],
            ['dataset_subsets.id', 'dataset_subsets.dataset_id'],
            ondelete='CASCADE',
        ),
        ForeignKeyConstraint(
            ['dataset_subset_id', 'timepoint_id'],
            ['dataset_subsets.id', 'dataset_subsets.timepoint_id'],
            ondelete='CASCADE',
        ),
        ForeignKeyConstraint(
            ['attempt_id', 'timepoint_id'],
            ['attempts.id', 'attempts.timepoint_id'],
            ondelete='CASCADE',
        ),
        ForeignKeyConstraint(
            ['series_id', 'attempt_id'],
            ['series.id', 'series.attempt_id'],
            ondelete='CASCADE',
        ),
        # Ensure no 'levels' are skipped when ownership is set
        CheckConstraint(
            'dataset_subset_id IS NULL OR timepoint_id IS NOT NULL',
            name='ch_dataset_files_requires_timepoint_if_parent_subset_exists',
        ),
        CheckConstraint(
            'attempt_id IS NULL OR timepoint_id IS NOT NULL',
            name='ch_dataset_files_requires_timepoint_if_owned_by_attempt',
        ),
        CheckConstraint(
            'series_id IS NULL OR attempt_id IS NOT NULL',
            name='ch_dataset_files_requires_attempt_if_owned_by_series',
        ),
    )

    def __repr__(self):
        return f'<DatasetFile {self.id}: ({self.file_id}, {self.label})>'


class DatasetError(TableMixin, Model):
    """Invalid items found in a dataset.

    When the configuration requires strict reporting, items not matching the
    configuration (and not deliberately ignored) need to be reported as errors.

    When multiple datasets with 'strict' set to True reference the same
    directory it can lead to files considered 'valid' in one to be reported as
    'invalid' and at risk of deletion in another. This is something to fix
    later (but not a big risk to us right now).
    """
    __tablename__ = 'dataset_errors'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(Integer, nullable=False)
    dataset_subset_id: Mapped[int] = mapped_column(Integer, nullable=True)
    date_added: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),  # pylint: disable=not-callable
        nullable=False,
    )
    relative_path: Mapped[Path] = mapped_column(PathType, nullable=False)
    error_message: Mapped[str] = mapped_column(String(256), nullable=False)
    ignored: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    dataset: Mapped['Dataset'] = relationship(
        'Dataset',
        back_populates='errors',
        overlaps='errors',
    )
    parent: Mapped['DatasetSubset'] = relationship(
        'DatasetSubset',
        back_populates='errors',
        overlaps='dataset, errors',
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ['dataset_id'],
            ['datasets.id'],
            ondelete='CASCADE',
        ),
        ForeignKeyConstraint(
            ['dataset_subset_id', 'dataset_id'],
            ['dataset_subsets.id', 'dataset_subsets.dataset_id'],
            ondelete='CASCADE',
        ),
        UniqueConstraint(
            'dataset_id',
            'relative_path',
            name='uq_dataset_id_and_rel_path_in_dataset_errors',
        ),
    )

    @property
    def full_path(self):
        """Return the absolute path to the subdir of the error.
        """
        return self.dataset.source_dir.path / self.relative_path

    def __repr__(self):
        return f'<DatasetError {self.id}: {self.relative_path}>'
