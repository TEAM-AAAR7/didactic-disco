
from flask import g, has_request_context
from flask_sqlalchemy.session import Session


class TenantSession(Session):
    def get_bind(self, mapper=None, clause=None, bind=None, **kwargs):
        if bind is not None:
            return bind

        if has_request_context():
            tenant_engine = getattr(g, "tenant_engine", None)
            if tenant_engine is not None:
                return tenant_engine

        return super().get_bind(
            mapper=mapper,
            clause=clause,
            bind=bind,
            **kwargs
        )
