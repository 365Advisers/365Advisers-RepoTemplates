name: Bug report
about: Create a report for a bug in the platform
title: Bug report
labels: bug
body:
  - type: markdown
    attributes:
      value: |-
        Please describe the bug and how to reproduce it.
  - type: input
    id: steps
    attributes:
      label: Steps to reproduce
  - type: textarea
    id: expected
    attributes:
      label: Expected behavior
  - type: textarea
    id: actual
    attributes:
      label: Actual behavior
  - type: textarea
    id: additional
    attributes:
      label: Additional context
