"""Improved data structures with validation and immutability for the PDF extraction pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Tuple, TYPE_CHECKING
import re

from exceptions import ValidationError

if TYPE_CHECKING:
    from level3_headings import Level3Heading
    from section_processors.section_3_1 import TableContent


@dataclass(frozen=True)
class TableCaption:
    """Immutable representation of a table caption."""
    
    label: str
    title: str
    source_line: str
    
    def __post_init__(self) -> None:
        """Validate the table caption data."""
        if not self.label or not isinstance(self.label, str):
            raise ValidationError(f"Table label must be a non-empty string, got: {self.label}")
        
        if not self.title or not isinstance(self.title, str):
            raise ValidationError(f"Table title must be a non-empty string, got: {self.title}")
        
        # Validate label format (should be like "3.1a", "3.1b", etc.)
        if not re.match(r"^3\.1[a-j]$", self.label):
            raise ValidationError(f"Invalid table label format: {self.label}")


@dataclass(frozen=True)
class SectionContent:
    """Immutable representation of section content."""
    
    lines: Tuple[str, ...] = field(default_factory=tuple)
    tables: Tuple[TableCaption, ...] = field(default_factory=tuple)
    level3_headings: Tuple[Level3Heading, ...] = field(default_factory=tuple)
    
    def __post_init__(self) -> None:
        """Validate section content."""
        # Ensure all lines are strings
        for i, line in enumerate(self.lines):
            if not isinstance(line, str):
                raise ValidationError(f"Line {i} must be a string, got: {type(line)}")
        
        # Validate table captions
        for i, table in enumerate(self.tables):
            if not isinstance(table, TableCaption):
                raise ValidationError(f"Table {i} must be a TableCaption instance, got: {type(table)}")


@dataclass(frozen=True)
class Section:
    """Immutable representation of a document section with validation."""
    
    number: str
    title: str
    level: int
    content: SectionContent = field(default_factory=SectionContent)
    
    def __post_init__(self) -> None:
        """Validate section data."""
        if not self.number or not isinstance(self.number, str):
            raise ValidationError(f"Section number must be a non-empty string, got: {self.number}")
        
        if not self.title or not isinstance(self.title, str):
            raise ValidationError(f"Section title must be a non-empty string, got: {self.title}")
        
        if not isinstance(self.level, int) or self.level < 1 or self.level > 6:
            raise ValidationError(f"Section level must be an integer between 1 and 6, got: {self.level}")
        
        # Validate section number format
        if not re.match(r"^(\d+(?:\.\d+)*)$|^0$", self.number):
            raise ValidationError(f"Invalid section number format: {self.number}")
    
    @property
    def lines(self) -> Tuple[str, ...]:
        """Get section lines for backward compatibility."""
        return self.content.lines
    
    @property
    def tables(self) -> Tuple[TableCaption, ...]:
        """Get section tables for backward compatibility."""
        return self.content.tables
    
    @property
    def level3_headings(self) -> Tuple[Level3Heading, ...]:
        """Get level3 headings for backward compatibility."""
        return self.content.level3_headings
    
    def add_line(self, line: str) -> Section:
        """Return a new Section with an additional line."""
        if not isinstance(line, str):
            raise ValidationError(f"Line must be a string, got: {type(line)}")
        
        new_lines = self.content.lines + (line,)
        new_content = SectionContent(
            lines=new_lines,
            tables=self.content.tables,
            level3_headings=self.content.level3_headings
        )
        return Section(self.number, self.title, self.level, new_content)
    
    def add_table(self, table: TableCaption) -> Section:
        """Return a new Section with an additional table."""
        if not isinstance(table, TableCaption):
            raise ValidationError(f"Table must be a TableCaption instance, got: {type(table)}")
        
        new_tables = self.content.tables + (table,)
        new_content = SectionContent(
            lines=self.content.lines,
            tables=new_tables,
            level3_headings=self.content.level3_headings
        )
        return Section(self.number, self.title, self.level, new_content)
    
    def add_level3_heading(self, heading: Level3Heading) -> Section:
        """Return a new Section with an additional level3 heading."""
        new_headings = self.content.level3_headings + (heading,)
        new_content = SectionContent(
            lines=self.content.lines,
            tables=self.content.tables,
            level3_headings=new_headings
        )
        return Section(self.number, self.title, self.level, new_content)
    
    def to_markdown(self) -> str:
        """Convert section to Markdown format."""
        hashes = "#" * self.level
        heading = f"{hashes} {self.number} {self.title}".strip()
        body = "\n".join(self.lines).strip()
        if body:
            return f"{heading}\n\n{body}\n"
        return f"{heading}\n"


@dataclass(frozen=True)
class ProcessingResult:
    """Immutable representation of processing results."""
    
    markdown: Optional[str]
    section_span: Tuple[Optional[int], Optional[int]]
    table_contents: Tuple[Tuple[str, 'TableContent'], ...] = field(default_factory=tuple)
    
    def __post_init__(self) -> None:
        """Validate processing result."""
        if self.markdown is not None and not isinstance(self.markdown, str):
            raise ValidationError(f"Markdown must be a string or None, got: {type(self.markdown)}")
        
        start, end = self.section_span
        if start is not None and not isinstance(start, int):
            raise ValidationError(f"Section span start must be an integer or None, got: {type(start)}")
        
        if end is not None and not isinstance(end, int):
            raise ValidationError(f"Section span end must be an integer or None, got: {type(end)}")
        
        if start is not None and end is not None and start > end:
            raise ValidationError(f"Section span start ({start}) cannot be greater than end ({end})")


# Factory functions for creating validated instances
def create_section(number: str, title: str, level: int) -> Section:
    """Create a validated Section instance."""
    return Section(number=number, title=title, level=level)


def create_table_caption(label: str, title: str, source_line: str) -> TableCaption:
    """Create a validated TableCaption instance."""
    return TableCaption(label=label, title=title, source_line=source_line)


def create_processing_result(
    markdown: Optional[str] = None,
    section_span: Tuple[Optional[int], Optional[int]] = (None, None),
    table_contents: Optional[dict] = None
) -> ProcessingResult:
    """Create a validated ProcessingResult instance."""
    table_tuple = tuple(table_contents.items()) if table_contents else tuple()
    return ProcessingResult(
        markdown=markdown,
        section_span=section_span,
        table_contents=table_tuple
    )

