from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)
app.secret_key = "estoque-dev-troque-em-producao"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///estoque.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


# ----------------------------- Modelos -----------------------------

class Material(db.Model):
    """Matéria-prima / insumo."""
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    unidade = db.Column(db.String(20), nullable=False, default="un")
    quantidade = db.Column(db.Float, nullable=False, default=0.0)
    minimo = db.Column(db.Float, nullable=False, default=0.0)
    categoria = db.Column(db.String(50), nullable=True)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    def estoque_baixo(self):
        return self.quantidade <= self.minimo


class Produto(db.Model):
    """Produto acabado pronto para venda."""
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    descricao = db.Column(db.String(200), nullable=True)
    preco = db.Column(db.Float, nullable=False, default=0.0)
    quantidade = db.Column(db.Float, nullable=False, default=0.0)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)


class Receita(db.Model):
    """Ficha técnica: quanto de cada material consome para fazer 1 unidade do produto."""
    id = db.Column(db.Integer, primary_key=True)
    produto_id = db.Column(db.Integer, db.ForeignKey("produto.id"), nullable=False)
    material_id = db.Column(db.Integer, db.ForeignKey("material.id"), nullable=False)
    quantidade = db.Column(db.Float, nullable=False)  # quantidade de material por unidade do produto

    produto = db.relationship("Produto", backref="receita")
    material = db.relationship("Material")


class MovimentacaoMaterial(db.Model):
    """Histórico de entrada/saída de matérias-primas."""
    id = db.Column(db.Integer, primary_key=True)
    material_id = db.Column(db.Integer, db.ForeignKey("material.id"), nullable=False)
    tipo = db.Column(db.String(10), nullable=False)  # "entrada" ou "saida"
    quantidade = db.Column(db.Float, nullable=False)
    data = db.Column(db.DateTime, default=datetime.utcnow)
    observacao = db.Column(db.String(200), nullable=True)

    material = db.relationship("Material")


class Producao(db.Model):
    """Registro de produção: consome materiais e gera produto acabado."""
    id = db.Column(db.Integer, primary_key=True)
    produto_id = db.Column(db.Integer, db.ForeignKey("produto.id"), nullable=False)
    quantidade = db.Column(db.Float, nullable=False)  # unidades produzidas
    data = db.Column(db.DateTime, default=datetime.utcnow)

    produto = db.relationship("Produto")


class Venda(db.Model):
    """Registro de venda: dá baixa no produto acabado."""
    id = db.Column(db.Integer, primary_key=True)
    produto_id = db.Column(db.Integer, db.ForeignKey("produto.id"), nullable=False)
    quantidade = db.Column(db.Float, nullable=False)
    data = db.Column(db.DateTime, default=datetime.utcnow)
    cliente = db.Column(db.String(100), nullable=True)

    produto = db.relationship("Produto")


# ----------------------------- Banco -----------------------------

with app.app_context():
    db.create_all()


# ----------------------------- Rotas -----------------------------

@app.route("/")
def index():
    total_materiais = Material.query.count()
    total_produtos = Produto.query.count()
    materiais_baixo = Material.query.filter(
        Material.quantidade <= Material.minimo
    ).all()
    produtos_baixo = Produto.query.filter(Produto.quantidade <= 5).all()
    ultimas_mov = MovimentacaoMaterial.query.order_by(
        MovimentacaoMaterial.data.desc()
    ).limit(5).all()
    return render_template(
        "index.html",
        total_materiais=total_materiais,
        total_produtos=total_produtos,
        materiais_baixo=materiais_baixo,
        produtos_baixo=produtos_baixo,
        ultimas_mov=ultimas_mov,
    )


# --- Materiais ---

@app.route("/materiais")
def materiais():
    lista = Material.query.order_by(Material.nome).all()
    return render_template("materiais.html", materiais=lista)


@app.route("/materiais/novo", methods=["GET", "POST"])
def material_novo():
    if request.method == "POST":
        m = Material(
            nome=request.form["nome"],
            unidade=request.form.get("unidade", "un"),
            quantidade=float(request.form.get("quantidade") or 0),
            minimo=float(request.form.get("minimo") or 0),
            categoria=request.form.get("categoria") or None,
        )
        db.session.add(m)
        db.session.commit()
        flash("Material cadastrado com sucesso!", "success")
        return redirect(url_for("materiais"))
    return render_template("materiais_form.html", material=None, action=url_for("material_novo"))


@app.route("/materiais/<int:id>/editar", methods=["GET", "POST"])
def material_editar(id):
    m = Material.query.get_or_404(id)
    if request.method == "POST":
        m.nome = request.form["nome"]
        m.unidade = request.form.get("unidade", "un")
        m.minimo = float(request.form.get("minimo") or 0)
        m.categoria = request.form.get("categoria") or None
        db.session.commit()
        flash("Material atualizado!", "success")
        return redirect(url_for("materiais"))
    return render_template("materiais_form.html", material=m, action=url_for("material_editar", id=id))


@app.route("/materiais/<int:id>/excluir")
def material_excluir(id):
    m = Material.query.get_or_404(id)
    db.session.delete(m)
    db.session.commit()
    flash("Material excluído!", "info")
    return redirect(url_for("materiais"))


@app.route("/materiais/<int:id>/entrada", methods=["GET", "POST"])
def material_entrada(id):
    m = Material.query.get_or_404(id)
    if request.method == "POST":
        qtd = float(request.form["quantidade"])
        obs = request.form.get("observacao") or ""
        m.quantidade += qtd
        db.session.add(
            MovimentacaoMaterial(
                material_id=m.id, tipo="entrada", quantidade=qtd, observacao=obs
            )
        )
        db.session.commit()
        flash(f"Entrada de {qtd} {m.unidade} registrada!", "success")
        return redirect(url_for("materiais"))
    return render_template("movimento.html", material=m, tipo="entrada", action=url_for("material_entrada", id=id))


@app.route("/materiais/<int:id>/ajustar", methods=["POST"])
def material_ajustar(id):
    m = Material.query.get_or_404(id)
    delta = float(request.form.get("delta") or 1)
    m.quantidade += delta
    db.session.add(MovimentacaoMaterial(
        material_id=m.id,
        tipo="entrada" if delta > 0 else "saida",
        quantidade=abs(delta),
        observacao=f"Ajuste rápido de {delta:+}",
    ))
    db.session.commit()
    flash(f"Estoque de {m.nome} ajustado em {delta:+}!", "success")
    return redirect(url_for("materiais"))


@app.route("/materiais/<int:id>/saida", methods=["GET", "POST"])
def material_saida(id):
    m = Material.query.get_or_404(id)
    if request.method == "POST":
        qtd = float(request.form["quantidade"])
        obs = request.form.get("observacao") or ""
        if qtd > m.quantidade:
            flash("Estoque insuficiente para essa saída!", "danger")
            return redirect(url_for("material_saida", id=id))
        m.quantidade -= qtd
        db.session.add(
            MovimentacaoMaterial(
                material_id=m.id, tipo="saida", quantidade=qtd, observacao=obs
            )
        )
        db.session.commit()
        flash(f"Saída de {qtd} {m.unidade} registrada!", "success")
        return redirect(url_for("materiais"))
    return render_template("movimento.html", material=m, tipo="saida", action=url_for("material_saida", id=id))


# --- Produtos ---

@app.route("/produtos")
def produtos():
    lista = Produto.query.order_by(Produto.nome).all()
    return render_template("produtos.html", produtos=lista)


@app.route("/produtos/novo", methods=["GET", "POST"])
def produto_novo():
    if request.method == "POST":
        p = Produto(
            nome=request.form["nome"],
            descricao=request.form.get("descricao") or None,
            preco=float(request.form.get("preco") or 0),
            quantidade=float(request.form.get("quantidade") or 0),
        )
        db.session.add(p)
        db.session.commit()
        flash("Produto cadastrado com sucesso!", "success")
        return redirect(url_for("produtos"))
    return render_template("produtos_form.html", produto=None, action=url_for("produto_novo"))


@app.route("/produtos/<int:id>/editar", methods=["GET", "POST"])
def produto_editar(id):
    p = Produto.query.get_or_404(id)
    if request.method == "POST":
        p.nome = request.form["nome"]
        p.descricao = request.form.get("descricao") or None
        p.preco = float(request.form.get("preco") or 0)
        db.session.commit()
        flash("Produto atualizado!", "success")
        return redirect(url_for("produtos"))
    return render_template("produtos_form.html", produto=p, action=url_for("produto_editar", id=id))


@app.route("/produtos/<int:id>/excluir")
def produto_excluir(id):
    p = Produto.query.get_or_404(id)
    db.session.delete(p)
    db.session.commit()
    flash("Produto excluído!", "info")
    return redirect(url_for("produtos"))


@app.route("/produtos/<int:id>/ajustar", methods=["POST"])
def produto_ajustar(id):
    p = Produto.query.get_or_404(id)
    delta = float(request.form.get("delta") or 1)
    p.quantidade += delta
    db.session.commit()
    flash(f"Estoque de {p.nome} ajustado em {delta:+}!", "success")
    return redirect(url_for("produtos"))


# --- Receita / Ficha técnica ---

@app.route("/receitas/<int:produto_id>", methods=["GET", "POST"])
def receita(produto_id):
    p = Produto.query.get_or_404(produto_id)
    materiais = Material.query.order_by(Material.nome).all()
    if request.method == "POST":
        # remove receita antiga e salva a nova
        Receita.query.filter_by(produto_id=p.id).delete()
        for mat in materiais:
            qtd = request.form.get(f"qtd_{mat.id}")
            if qtd and float(qtd) > 0:
                db.session.add(
                    Receita(produto_id=p.id, material_id=mat.id, quantidade=float(qtd))
                )
        db.session.commit()
        flash("Ficha técnica atualizada!", "success")
        return redirect(url_for("produtos"))
    return render_template("receita_form.html", produto=p, materiais=materiais)


# --- Produção ---

@app.route("/producao", methods=["GET", "POST"])
def producao():
    produtos = Produto.query.order_by(Produto.nome).all()
    if request.method == "POST":
        p = Produto.query.get_or_404(int(request.form["produto_id"]))
        qtd = float(request.form["quantidade"])
        receitas = Receita.query.filter_by(produto_id=p.id).all()

        # Verifica estoque de materiais antes de produzir
        for r in receitas:
            necessario = r.quantidade * qtd
            if r.material.quantidade < necessario:
                flash(
                    f"Estoque insuficiente de {r.material.nome}. "
                    f"Necessário: {necessario} {r.material.unidade}, "
                    f"disponível: {r.material.quantidade} {r.material.unidade}.",
                    "danger",
                )
                return redirect(url_for("producao"))

        # Baixa nos materiais
        for r in receitas:
            r.material.quantidade -= r.quantidade * qtd
            db.session.add(
                MovimentacaoMaterial(
                    material_id=r.material.id,
                    tipo="saida",
                    quantidade=r.quantidade * qtd,
                    observacao=f"Produção de {qtd} {p.nome}",
                )
            )

        # Entrada no produto acabado
        p.quantidade += qtd
        db.session.add(Producao(produto_id=p.id, quantidade=qtd))
        db.session.commit()
        flash(f"Produção de {qtd} {p.nome} concluída!", "success")
        return redirect(url_for("producao"))
    return render_template("producao.html", produtos=produtos)


# --- Vendas ---

@app.route("/vendas", methods=["GET", "POST"])
def vendas():
    produtos = Produto.query.order_by(Produto.nome).all()
    if request.method == "POST":
        p = Produto.query.get_or_404(int(request.form["produto_id"]))
        qtd = float(request.form["quantidade"])
        cliente = request.form.get("cliente") or None
        if qtd > p.quantidade:
            flash("Estoque insuficiente do produto para venda!", "danger")
            return redirect(url_for("vendas"))
        p.quantidade -= qtd
        db.session.add(Venda(produto_id=p.id, quantidade=qtd, cliente=cliente))
        db.session.commit()
        flash(f"Venda de {qtd} {p.nome} registrada!", "success")
        return redirect(url_for("vendas"))
    lista = Venda.query.order_by(Venda.data.desc()).all()
    return render_template("vendas.html", produtos=produtos, vendas=lista)


# --- Movimentações ---

@app.route("/movimentacoes")
def movimentacoes():
    lista = MovimentacaoMaterial.query.order_by(
        MovimentacaoMaterial.data.desc()
    ).all()
    return render_template("movimentacoes.html", movimentacoes=lista)


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)