import uuid
from fastapi import HTTPException

from api.controller import Controller
from api.model import CamelModel


class RoomInfo(CamelModel):
    room_id: str
    room_name: str
    image_ids: list[str]
    participant_count: int
    participants: list[dict] = []


class CreateRoomRequest(CamelModel):
    name: str
    image_ids: list[str]


class AddImageRequest(CamelModel):
    # Le nom en camelCase « imageId » est produit automatiquement par CamelModel.
    # C est la forme exacte envoyee par NexusCare (meetings.service.ts).
    image_id: str


class RoomController(Controller):
    def __init__(self, sessions: dict) -> None:
        super().__init__("room")
        self.sessions = sessions

        self.add_api_route("/rooms", self.list_rooms, methods=["GET"])
        self.add_api_route("/rooms", self.create_room, methods=["POST"])
        self.add_api_route("/rooms/{room_id}", self.get_room, methods=["GET"])
        self.add_api_route("/rooms/{room_id}/images", self.add_image, methods=["PATCH"])

    @staticmethod
    def _info(session) -> RoomInfo:
        # Les quatre routes renvoyaient le meme bloc recopie : il est ici une seule fois.
        return RoomInfo(
            room_id=session.room_id,
            room_name=session.room_name,
            image_ids=session.image_ids,
            participant_count=len(session.authors),
            participants=[
                {"authorId": a.author_id, "name": a.name, "color": a.color}
                for a in session.known_authors.values()
            ],
        )

    def _session_or_404(self, room_id: str):
        session = self.sessions.get(room_id)
        if not session:
            raise HTTPException(status_code=404, detail="Room not found")
        return session

    def list_rooms(self) -> list[RoomInfo]:
        return [self._info(session) for session in self.sessions.values()]

    def create_room(self, request: CreateRoomRequest) -> RoomInfo:
        from controllers.draw import DrawSession
        room_id = str(uuid.uuid4())
        session = DrawSession(room_id=room_id, room_name=request.name, image_ids=request.image_ids)
        self.sessions[room_id] = session
        return self._info(session)

    def get_room(self, room_id: str) -> RoomInfo:
        return self._info(self._session_or_404(room_id))

    def add_image(self, room_id: str, request: AddImageRequest) -> RoomInfo:
        """Rattache une lame a une session deja ouverte, sans la recreer.

        Recreer la salle detruirait les participants connectes et leurs
        annotations en cours : c est pourquoi le rattachement se fait ici.
        """
        session = self._session_or_404(room_id)

        # Idempotent : NexusCare rejoue cet appel au demarrage et lors des
        # reparations, un meme identifiant ne doit pas etre ajoute deux fois.
        if request.image_id not in session.image_ids:
            session.image_ids.append(request.image_id)
            # Sans cette entree, toute annotation tracee sur la nouvelle lame
            # n aurait nulle part ou etre rangee.
            session.shapes.setdefault(request.image_id, [])

        return self._info(session)
