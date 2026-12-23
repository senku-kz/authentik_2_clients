# Usage: make <app1|app2|authentik> <up|down|logs>   e.g. `make app1 up`
#        make project-up, make project-down          everything at once
#        make app1-up                                same thing, hyphenated
#        make venv                                   local virtualenvs for both apps
SERVICES := app1 app2 authentik
ACTIONS  := up down logs
DIR_app1      := application_1
DIR_app2      := application_2
DIR_authentik := authentik

SELECTED := $(filter $(SERVICES),$(MAKECMDGOALS))

.PHONY: help venv project-up project-down $(SERVICES) $(ACTIONS) $(foreach s,$(SERVICES),$(addprefix $(s)-,$(ACTIONS)))

help:
	@sed -n '1,4s/^# \{0,1\}//p' Makefile

# Everything at once. authentik starts first and stops last; its data is kept.
project-up: authentik-up
	@$(MAKE) --no-print-directory app1-up app2-up
project-down: app1-down app2-down
	@$(MAKE) --no-print-directory authentik-down

# `make app1 up`: the service name only selects, the action does the work.
$(SERVICES):
	@$(if $(filter $(ACTIONS),$(MAKECMDGOALS)),:,echo "Add an action: make $@ up|down|logs"; exit 1)

$(ACTIONS):
	@$(if $(SELECTED),:,echo "Add a service: make app1|app2|authentik $@"; exit 1)
	@set -e; for s in $(SELECTED); do $(MAKE) --no-print-directory $$s-$@; done

define service_rules
$(1)-up:
	@$(if $(filter authentik,$(1)),test -f authentik/.env || cp authentik/.env.example authentik/.env; test -e .env || ln -s authentik/.env .env)
	docker compose --project-directory $(DIR_$(1)) up -d $(if $(filter authentik,$(1)),--wait,--build)
$(1)-down:
	docker compose --project-directory $(DIR_$(1)) down
$(1)-logs:
	docker compose --project-directory $(DIR_$(1)) logs -f
endef
$(foreach s,$(SERVICES),$(eval $(call service_rules,$(s))))

venv:
	@set -e; for d in $(DIR_app1) $(DIR_app2); do \
		PYENV_VERSION=$$(cat .python-version) pyenv exec python -m venv $$d/.venv; \
		$$d/.venv/bin/pip install -q -r $$d/requirements.txt; \
		echo "$$d/.venv ready"; \
	done
