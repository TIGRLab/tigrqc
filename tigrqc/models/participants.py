"""Models and relations related to participants.
"""
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (Boolean, Column, DateTime, ForeignKey,
                        ForeignKeyConstraint, Integer, String,
                        Table, UniqueConstraint)
from sqlalchemy.ext.associationproxy import AssociationProxy, association_proxy
from sqlalchemy.orm import (Mapped, attribute_keyed_dict, mapped_column,
                            relationship)

from tigrqc.extensions import db
from tigrqc.models.mixins import TableMixin
from tigrqc.models.types import PaddedNumType

if TYPE_CHECKING:
    from flask_sqlalchemy.model import Model

    from tigrqc.models.project import Project, ProjectSite, Site
else:
    Model = db.Model

class Timepoint(TableMixin, Model):
    """A single timepoint of data for a subject.

    Right now this only allows one study per timepoint. Also doesn't
    allow a null site (which could be problematic for some bids data.)
    """
    __tablename__ = 'timepoints'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )
    site_id: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )
    subject_id: Mapped[str] = mapped_column(String(32), nullable=False)
    num: Mapped[str] = mapped_column(PaddedNumType(width=2), nullable=False)
    is_phantom: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    project_site: Mapped['ProjectSite'] = relationship(
        'ProjectSite',
        back_populates='timepoints',
    )
    project: AssociationProxy['Project'] = association_proxy(
        'project_site', 'project'
    )
    site: AssociationProxy['Site'] = association_proxy(
        'project_site', 'site'
    )
    attempts: Mapped[dict[str, 'Attempt']] = relationship(
        'Attempt',
        back_populates='timepoint',
        collection_class=attribute_keyed_dict('num'),
        cascade='all, delete-orphan',
        passive_deletes=True,
    )
    dataset_dirs: Mapped[list['DatasetSubset']] = relationship(
        'DatasetSubset',
        back_populates='timepoint',
        cascade='all, delete-orphan',
        passive_deletes=True,
        overlaps='attempt',
    )
    dataset_files: Mapped[list['DatasetFile']] = relationship(
        'DatasetFile',
        back_populates='timepoint',
        cascade='all, delete-orphan',
        passive_deletes=True,
        overlaps='attempt',
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ['project_id', 'site_id'],
            ['project_sites.project_id', 'project_sites.site_id'],
            ondelete='CASCADE',
        ),
        UniqueConstraint(
            'project_id',
            'site_id',
            'subject_id',
            'num',
            name='uq_subject_and_timepoint_num_per_project_and_scan_site',
        ),
    )

    def __repr__(self):
        if self.is_phantom:
            return f'<Timepoint[{self.id}] - PHA - {self.subject_id}>'
        return f'<Timepoint[{self.id}] - ({self.subject_id}, {self.num})>'


class Attempt(TableMixin, Model):
    """An uninterrupted collection of scans.

    Most timepoints will have one 'attempt', but if something goes wrong and
    the scanner is stopped/restarted then the 'attempt' number increments
    by one.
    """
    __tablename__ = 'attempts'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    timepoint_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('timepoints.id', ondelete='CASCADE'),
        nullable=False,
    )
    num: Mapped[str] = mapped_column(PaddedNumType(width=2), nullable=False)
    # Not readily available from sidecars
    scan_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    timepoint: Mapped['Timepoint'] = relationship(
        'Timepoint',
        back_populates='attempts',
    )
    scans: Mapped[list['Series']] = relationship(
        'Series',
        back_populates='attempt',
        cascade='all, delete-orphan',
        passive_deletes=True,
        order_by='Series.num',
    )
    dataset_dirs: Mapped[list['DatasetSubset']] = relationship(
        'DatasetSubset',
        back_populates='attempt',
        cascade='all, delete-orphan',
        passive_deletes=True,
        overlaps='dataset_dirs, timepoint, series',
    )
    dataset_files: Mapped[list['DatasetFiles']] = relationship(
        'DatasetFile',
        back_populates='attempt',
        cascade='all, delete-orphan',
        passive_deletes=True,
        overlaps='dataset_files, timepoint, series',
    )

    __table_args__ = (
        UniqueConstraint(
            'timepoint_id',
            'num',
            name='uq_timepoint_id_attempt_num_per_attempt',
        ),
        # Logically redundant but needed for comp. ForeignKeys
        UniqueConstraint(
            'id',
            'timepoint_id',
            name='uq_id_and_timepoint_id_per_attempt',
        ),
    )

    def __repr__(self):
        return f'<Attempt[{self.id}] - ({self.timepoint_id}, {self.num}>)'


class Series(TableMixin, Model):
    """A single scan series collected for a participant.
    """
    __tablename__ = 'series'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    attempt_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('attempts.id', ondelete='CASCADE'),
        nullable=False,
    )
    num: Mapped[int] = mapped_column(
        PaddedNumType(width=2), nullable=False
    )
    description: Mapped[int] = mapped_column(String(64), nullable=False)

    attempt: Mapped['Attempt'] = relationship(
        'Attempt',
        back_populates='scans',
    )
    dataset_dirs: Mapped[list['DatasetSubset']] = relationship(
        'DatasetSubset',
        back_populates='series',
        cascade='all, delete-orphan',
        passive_deletes=True,
        overlaps='dataset_dirs, attempt',
    )
    dataset_files: Mapped[list['DatasetFiles']] = relationship(
        'DatasetFile',
        back_populates='series',
        cascade='all, delete-orphan',
        passive_deletes=True,
        overlaps='dataset_files, attempt',
    )

    __table_args__ = (
        UniqueConstraint(
            'attempt_id',
            'num',
            name='uq_attempt_id_and_series_num_per_series',
        ),
        # Logically redundant but needed for comp. ForeignKeys
        UniqueConstraint(
            'id',
            'attempt_id',
            name='uq_id_and_attempt_id_per_series',
        ),
    )

    def __repr__(self):
        return f'<Series[{self.id}] - {self.num}: {self.description}>'
