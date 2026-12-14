from datetime import datetime
from sqlalchemy import (Column, Integer, String, Float, Boolean, DateTime,
                        ForeignKey, LargeBinary, UniqueConstraint)
from sqlalchemy.orm import relationship
from .core.database import Base

class Usuario(Base):
    __tablename__ = "usuarios"
    id = Column(Integer, primary_key=True)
    nome = Column(String, nullable=False)
    cpf = Column(String, unique=True, nullable=False)
    telefone = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    senha_hash = Column(String, nullable=False)
    is_admin = Column(Boolean, default=False)
    criado_em = Column(DateTime, default=datetime.utcnow)

class Consentimento(Base):  # LGPD
    __tablename__ = "consentimentos"
    id = Column(Integer, primary_key=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    tipo = Column(String, default="biometria_facial")
    aceito = Column(Boolean, nullable=False)
    data = Column(DateTime, default=datetime.utcnow)

class EmbeddingFacial(Base):  # guarda só o vetor (criptografado), nunca a foto
    __tablename__ = "embeddings_faciais"
    id = Column(Integer, primary_key=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), unique=True, nullable=False)
    embedding_cifrado = Column(LargeBinary, nullable=False)
    criado_em = Column(DateTime, default=datetime.utcnow)

class Onibus(Base):
    __tablename__ = "onibus"
    id = Column(Integer, primary_key=True)
    placa = Column(String, unique=True, nullable=False)
    modelo = Column(String)
    capacidade = Column(Integer, nullable=False)
    device_token = Column(String, unique=True)  # autentica a ESP32-CAM

class Motorista(Base):
    __tablename__ = "motoristas"
    id = Column(Integer, primary_key=True)
    nome = Column(String, nullable=False)
    cnh = Column(String, unique=True, nullable=False)
    telefone = Column(String)

class Rota(Base):
    __tablename__ = "rotas"
    id = Column(Integer, primary_key=True)
    origem = Column(String, nullable=False)
    destino = Column(String, nullable=False)

class Viagem(Base):
    __tablename__ = "viagens"
    id = Column(Integer, primary_key=True)
    rota_id = Column(Integer, ForeignKey("rotas.id"), nullable=False)
    onibus_id = Column(Integer, ForeignKey("onibus.id"), nullable=False)
    motorista_id = Column(Integer, ForeignKey("motoristas.id"))
    partida = Column(DateTime, nullable=False)
    preco = Column(Float, nullable=False)
    status = Column(String, default="agendada")
    rota = relationship("Rota")
    onibus = relationship("Onibus")

class Passagem(Base):
    __tablename__ = "passagens"
    __table_args__ = (UniqueConstraint("viagem_id", "assento"),)  # impede vender o mesmo assento 2x
    id = Column(Integer, primary_key=True)
    viagem_id = Column(Integer, ForeignKey("viagens.id"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    assento = Column(Integer, nullable=False)
    status = Column(String, default="valida")  # valida | utilizada | cancelada
    criado_em = Column(DateTime, default=datetime.utcnow)

class Embarque(Base):
    __tablename__ = "embarques"
    id = Column(Integer, primary_key=True)
    passagem_id = Column(Integer, ForeignKey("passagens.id"), unique=True, nullable=False)
    metodo = Column(String, default="facial")  # facial | manual
    data = Column(DateTime, default=datetime.utcnow)

class TentativaNegada(Base):
    __tablename__ = "tentativas_negadas"
    id = Column(Integer, primary_key=True)
    viagem_id = Column(Integer, ForeignKey("viagens.id"))
    usuario_id = Column(Integer, ForeignKey("usuarios.id"))  # nulo se rosto não reconhecido
    motivo = Column(String, nullable=False)
    data = Column(DateTime, default=datetime.utcnow)

class Posicao(Base):  # histórico de GPS enviado pela ESP32 do ônibus
    __tablename__ = "posicoes"
    id = Column(Integer, primary_key=True)
    onibus_id = Column(Integer, ForeignKey("onibus.id"), nullable=False, index=True)
    viagem_id = Column(Integer, ForeignKey("viagens.id"), index=True)  # nulo se não há viagem ativa
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    velocidade = Column(Float)
    data = Column(DateTime, default=datetime.utcnow)

class Parada(Base):
    __tablename__ = "paradas"
    id = Column(Integer, primary_key=True)
    viagem_id = Column(Integer, ForeignKey("viagens.id"), nullable=False, index=True)
    onibus_id = Column(Integer, ForeignKey("onibus.id"), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    obrigatoria = Column(Boolean, default=True)
    descricao = Column(String)
    data = Column(DateTime, default=datetime.utcnow)

class AlertaPanico(Base):
    __tablename__ = "alertas_panico"
    id = Column(Integer, primary_key=True)
    onibus_id = Column(Integer, ForeignKey("onibus.id"), nullable=False)
    viagem_id = Column(Integer, ForeignKey("viagens.id"))
    latitude = Column(Float)
    longitude = Column(Float)
    status = Column(String, default="aberto")  # aberto | resolvido
    data = Column(DateTime, default=datetime.utcnow)
    resolvido_em = Column(DateTime)

class Pagamento(Base):  # nunca é apagado: o id vira a external_reference ("bf-<id>") no Mercado Pago
    __tablename__ = "pagamentos"
    id = Column(Integer, primary_key=True)
    passagem_id = Column(Integer, ForeignKey("passagens.id"))  # nulo se a reserva expirou
    preference_id = Column(String)
    init_point = Column(String)
    payment_id = Column(String, unique=True)
    status = Column(String, default="pendente")  # pendente | aprovado | expirado
    valor = Column(Float, nullable=False)
    criado_em = Column(DateTime, default=datetime.utcnow)
