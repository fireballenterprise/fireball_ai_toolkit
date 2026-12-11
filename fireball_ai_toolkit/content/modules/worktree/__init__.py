"""Parent/child git worktrees — one feature branch per child folder beside the parent (``<repo>_worktrees/<name>``).

``create`` syncs the parent's development and makes the child, ``list`` reports each child's PR state, cleanliness and
whether it may be deleted, ``delete`` removes one eligible child and its local branch, ``sync_development``
fast-forwards the parent. The skills (/worktree-create, -list, -delete, -cleanup) call these; the safety logic lives
only in ``common``.
"""
