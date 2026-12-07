"""
Navigation for all menus (main menu, account menus, topics, footer and
sitemap), built in two layers, with shared constants:

- ``builders``: pure functions that build each menu from the plain data in
  ``types``. No request, user, database, CMS menu or URL resolving, so they can
  be tested on their own.
- ``constants``: the apphooks and ids that decide where a page goes.
- ``manifest``: where each route belongs (an app, a section, a flow), declared
  once per app on its apphook.
- ``services``: ``RequestNavigation``, the entry point for views, context
  processors and plugins. Gathers that data for a request (queries, CMS menu,
  session) and calls the builders.
"""
