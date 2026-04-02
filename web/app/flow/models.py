from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass

class FlowModel(Base):
    __tablename__ = "flows"  # pyright: ignore[reportUnannotatedClassAttribute]

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    start_task: Mapped[str] = mapped_column(String, nullable=False)

    tasks: Mapped[list["TaskModel"]] = relationship(
        back_populates="flow",
        cascade="save-update, merge",
    )
    conditions: Mapped[list["ConditionModel"]] = relationship(
        back_populates="flow",
        cascade="save-update, merge",
    )
    executions: Mapped[list["FlowExecutionModel"]] = relationship(
        back_populates="flow",
        cascade="save-update, merge",
    )


class TaskModel(Base):
    __tablename__ = "tasks"  # pyright: ignore[reportUnannotatedClassAttribute]

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    flow_id: Mapped[str | None] = mapped_column(ForeignKey("flows.id"), nullable=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    flow: Mapped["FlowModel | None"] = relationship(back_populates="tasks")


class ConditionModel(Base):
    __tablename__ = "conditions"  # pyright: ignore[reportUnannotatedClassAttribute]

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    flow_id: Mapped[str | None] = mapped_column(ForeignKey("flows.id"), nullable=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    outcome: Mapped[str] = mapped_column(String, nullable=False)
    source_task: Mapped[str] = mapped_column(String, nullable=False)
    target_task_success: Mapped[str] = mapped_column(String, nullable=False)
    target_task_failure: Mapped[str] = mapped_column(String, nullable=False)

    flow: Mapped["FlowModel | None"] = relationship(back_populates="conditions")

class FlowExecutionModel(Base):
    __tablename__ = "flow_executions"  # pyright: ignore[reportUnannotatedClassAttribute]

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    flow_id: Mapped[str] = mapped_column(ForeignKey("flows.id"), nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    final_task: Mapped[str | None] = mapped_column(String, nullable=True)
    result_payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(String, nullable=False)

    flow: Mapped["FlowModel"] = relationship(back_populates="executions")
