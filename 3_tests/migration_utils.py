"""Migration utilities to help transition from old to new data structures.

This module provides utilities to convert between old mutable classes and new immutable dataclasses
while maintaining backward compatibility during the transition period.
"""

from typing import List, Dict, Any, TYPE_CHECKING

from data_structures import Section as NewSection, TableCaption as NewTableCaption, SectionContent
from sections import Section as OldSection, TableCaption as OldTableCaption

if TYPE_CHECKING:
    from level3_headings import Level3Heading


def migrate_old_section_to_new(old_section: OldSection) -> NewSection:
    """Convert an old mutable Section to a new immutable Section."""
    # Convert tables
    new_tables = tuple(
        NewTableCaption(
            label=table.label,
            title=table.title,
            source_line=table.source_line
        )
        for table in old_section.tables
    )
    
    # Convert lines to tuple
    new_lines = tuple(old_section.lines)
    
    # Convert level3 headings (if any)
    new_level3_headings = tuple(old_section.level3_headings)
    
    # Create content
    content = SectionContent(
        lines=new_lines,
        tables=new_tables,
        level3_headings=new_level3_headings
    )
    
    return NewSection(
        number=old_section.number,
        title=old_section.title,
        level=old_section.level,
        content=content
    )


def migrate_new_section_to_old(new_section: NewSection) -> OldSection:
    """Convert a new immutable Section to an old mutable Section for backward compatibility."""
    old_section = OldSection(
        number=new_section.number,
        title=new_section.title,
        level=new_section.level
    )
    
    # Add lines
    for line in new_section.lines:
        old_section.add_line(line)
    
    # Add tables
    for table in new_section.tables:
        old_table = OldTableCaption(
            label=table.label,
            title=table.title,
            source_line=table.source_line
        )
        old_section.tables.append(old_table)
    
    # Add level3 headings
    old_section.level3_headings.extend(new_section.level3_headings)
    
    return old_section


def migrate_sections_list(sections: List[OldSection]) -> List[NewSection]:
    """Convert a list of old sections to new sections."""
    return [migrate_old_section_to_new(section) for section in sections]


def validate_section_data(section_data: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and clean section data before creating Section instances."""
    validated = {}
    
    # Validate required fields
    if 'number' not in section_data or not section_data['number']:
        raise ValueError("Section must have a non-empty 'number' field")
    
    if 'title' not in section_data or not section_data['title']:
        raise ValueError("Section must have a non-empty 'title' field")
    
    if 'level' not in section_data or not isinstance(section_data['level'], int):
        raise ValueError("Section must have an integer 'level' field")
    
    validated['number'] = str(section_data['number']).strip()
    validated['title'] = str(section_data['title']).strip()
    validated['level'] = int(section_data['level'])
    
    # Validate level range
    if validated['level'] < 1 or validated['level'] > 6:
        raise ValueError(f"Section level must be between 1 and 6, got: {validated['level']}")
    
    return validated


class SectionBuilder:
    """Builder pattern for creating Section instances with validation."""
    
    def __init__(self, number: str, title: str, level: int):
        """Initialize builder with required section data."""
        validated = validate_section_data({
            'number': number,
            'title': title,
            'level': level
        })
        
        self._number = validated['number']
        self._title = validated['title']
        self._level = validated['level']
        self._lines: List[str] = []
        self._tables: List[NewTableCaption] = []
        self._level3_headings: List['Level3Heading'] = []
    
    def add_line(self, line: str) -> 'SectionBuilder':
        """Add a line to the section."""
        if not isinstance(line, str):
            raise ValueError(f"Line must be a string, got: {type(line)}")
        self._lines.append(line)
        return self
    
    def add_lines(self, lines: List[str]) -> 'SectionBuilder':
        """Add multiple lines to the section."""
        for line in lines:
            self.add_line(line)
        return self
    
    def add_table(self, label: str, title: str, source_line: str = "") -> 'SectionBuilder':
        """Add a table caption to the section."""
        table = NewTableCaption(
            label=label,
            title=title,
            source_line=source_line
        )
        self._tables.append(table)
        return self
    
    def add_level3_heading(self, heading: 'Level3Heading') -> 'SectionBuilder':
        """Add a level3 heading to the section."""
        self._level3_headings.append(heading)
        return self
    
    def build(self) -> NewSection:
        """Build the final Section instance."""
        content = SectionContent(
            lines=tuple(self._lines),
            tables=tuple(self._tables),
            level3_headings=tuple(self._level3_headings)
        )
        
        return NewSection(
            number=self._number,
            title=self._title,
            level=self._level,
            content=content
        )

