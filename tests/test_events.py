import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
import database, events

def future():
    return (datetime.now(timezone.utc)+timedelta(days=3)).isoformat()

class EventTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"events.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(events,"DB",self.path)]
        for p in self.patches:p.start()
        self.env_patch = patch.dict("os.environ", {"DIRECTOR_USER_ID": "900"})
        self.env_patch.start()
        await database.init_db();await events.init_events()
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.env_patch.stop()
        self.tmp.cleanup()
    async def test_registration_capacity_duplicate_and_leave(self):
        event_id=await events.create_event(900,"Torneio de Duelos","Competição amistosa entre participantes.",future(),2)
        await events.join_event(1701,event_id)
        with self.assertRaisesRegex(ValueError,"já está inscrito"):
            await events.join_event(1701,event_id)
        await events.join_event(1702,event_id)
        with self.assertRaisesRegex(ValueError,"vagas"):
            await events.join_event(1703,event_id)
        await events.leave_event(1701,event_id)
        await events.join_event(1703,event_id)
        rows=await events.list_events()
        self.assertEqual(rows[0][6],2)
    async def test_close_event_prevents_new_registrations(self):
        event_id=await events.create_event(900,"Concurso de Poções","Desafio de preparo de poções.",future(),10)
        await events.close_event(event_id,900)
        with self.assertRaisesRegex(ValueError,"encerradas"):
            await events.join_event(1701,event_id)
    async def test_event_creation_and_closure_require_director(self):
        with self.assertRaisesRegex(ValueError,"exclusiva"):
            await events.create_event(901,"Torneio Proibido","Evento criado por usuário sem autoridade.",future(),10)
        event_id=await events.create_event(900,"Torneio Autorizado","Evento institucional da Diretoria.",future(),10)
        with self.assertRaisesRegex(ValueError,"exclusiva"):
            await events.close_event(event_id,901)

    async def test_event_requires_timezone_and_future_date(self):
        with self.assertRaisesRegex(ValueError,"fuso horário"):
            await events.create_event(900,"Torneio Arcano","Competição de magia.", "2030-01-01T12:00:00",10)
        with self.assertRaisesRegex(ValueError,"futuro"):
            await events.create_event(900,"Torneio Arcano","Competição de magia.","2000-01-01T12:00:00+00:00",10)
    async def test_event_department_maintenance_blocks_registration(self):
        event_id=await events.create_event(900,"Torneio Arcano","Competição de magia.",future(),10)
        await database.set_module_enabled(900,"events",False,"Manutenção")
        with self.assertRaisesRegex(ValueError,"manutenção"):
            await events.join_event(1701,event_id)
if __name__=="__main__":unittest.main()
