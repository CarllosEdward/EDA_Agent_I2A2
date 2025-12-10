from database.models import APR, SessionLocal, init_db

class DBManager:
    def __init__(self):
        init_db()

    def get_session(self):
        return SessionLocal()

    def add_apr(self, apr_data):
        session = self.get_session()
        try:
            new_apr = APR(**apr_data)
            session.add(new_apr)
            session.commit()
            session.refresh(new_apr)
            return new_apr
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    def get_all_aprs(self):
        session = self.get_session()
        try:
            return session.query(APR).order_by(APR.created_at.desc()).all()
        finally:
            session.close()

    def get_apr_by_id(self, apr_id):
        session = self.get_session()
        try:
            return session.query(APR).filter(APR.id == apr_id).first()
        finally:
            session.close()
