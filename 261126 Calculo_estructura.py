"""Calculadora de cargas del filtro. Ejecutar con Python 3."""
import math
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tempfile import NamedTemporaryFile


def viento(superficie, pd, ce, altura, apoyo, cp, cs):
    fuerza = superficie * pd
    expuesta = fuerza * ce
    momento = expuesta * altura
    if momento and not apoyo:
        raise ValueError("Introduce una altura de apoyo mayor que cero para calcular el viento.")
    equivalente = momento / apoyo if apoyo else 0
    return fuerza, expuesta, momento, equivalente * cp, equivalente * cs


CAMPOS = [
    ('masa', 'Filtro y accesorios (kg)', '6500'),
    ('aislante', 'Superficie calorifugada (m²)', '78'),
    ('puertas', 'Superficie de puertas (m²)', '6'),
    ('plataforma', 'Superficie de plataformas (m²)', '0'),
    ('tolva', 'Masa de la tolva llena (kg)', '10000'),
    ('perimetro', 'Perímetro de perfiles superiores (m)', '11.6'),
    ('velocidad', 'Velocidad del viento (m/s)', '55'),
    ('nieve', 'Carga superficial de nieve (kN/m²)', '0.3'),
    ('ce', 'Coeficiente de exposición', '1.5'),
    ('cp', 'Coeficiente de presión', '0.8'),
    ('cs', 'Coeficiente de succión', '0.4'),
    ('sx', 'Superficie proyectada en X (m²)', '14'),
    ('sy', 'Superficie proyectada en Y (m²)', '26'),
    ('hx', 'Altura del centro de X (m)', '6.5'),
    ('hy', 'Altura del centro de Y (m)', '6.5'),
    ('apoyo', 'Altura del apoyo (m)', '5'),
]


def numero(valor):
    return format(valor, ".12g").replace(".", ",")


def formula(nombre, expresion, sustitucion, valor, unidad):
    return f"{nombre} = {expresion} = {sustitucion} ≈ {numero(valor)} {unidad}"


def calcular(d):
    n = numero
    verticales, ambiente, apoyos = [], [], []
    perimetro = d["perimetro"]
    casos = [
        ("Filtro y accesorios", "masa × g / 1000", "masa", 9.81 / 1000),
        ("Calorifugado", "superficie × 0,2", "aislante", 0.2),
        ("Mantenimiento de puertas", "superficie × 1,5", "puertas", 1.5),
        ("Tolva llena", "masa × g / 1000", "tolva", 9.81 / 1000),
        ("Nieve", "superficie de puertas × carga de nieve", "puertas", d["nieve"]),
    ]
    for nombre, expresion, clave, factor in casos:
        entrada = d[clave]
        carga = entrada * factor
        operacion = f"{n(entrada)} × {n(factor)}"
        if clave in ("masa", "tolva"):
            operacion = f"{n(entrada)} × 9,81 / 1000"
        filas = [formula("Carga", expresion, operacion, carga, "kN"),
                      formula("Cada apoyo (A1, A2, B1, B2)", "carga / 4",
                              f"{n(carga)} / 4", carga / 4, "kN")]
        if perimetro:
            filas.append(formula("Carga lineal", "carga / perímetro",
                                 f"{n(carga)} / {n(perimetro)}", carga / perimetro, "kN/m"))
        else:
            filas.append("Carga lineal = carga / perímetro (requiere un perímetro positivo).")

        verticales.append(((nombre, carga, carga / 4, carga / perimetro if perimetro else None, None), filas))

    area = d["plataforma"]
    mantenimiento = area * 2.5
    filas = [formula("Carga", "superficie × 2,5", f"{n(area)} × 2,5", mantenimiento, "kN")]
    if area:
        filas.append(formula("Carga superficial", "carga / superficie",
                             f"{n(mantenimiento)} / {n(area)}", mantenimiento / area, "kN/m²"))
    else:
        filas.append("Carga superficial = carga / superficie (sin superficie de plataforma).")

    verticales.append((("Plataformas", mantenimiento, None, None, 2.5 if area else None), filas))
    velocidad = d["velocidad"]
    pd = velocidad ** 2 * 1.2 / 2000
    ambiente.append((("Presión dinámica", "Pd = v² × ρ / (2 × 1000)", pd, "kN/m²"), [formula("Presión dinámica (Pd)", "v² × ρ / (2 × 1000)",
                  f"{n(velocidad)}² × 1,2 / (2 × 1000)", pd, "kN/m²")]))
    ce, apoyo = d["ce"], d["apoyo"]
    for eje in ("x", "y"):
        superficie, altura = d["s" + eje], d["h" + eje]
        f, fe, m, p, s = viento(superficie, pd, ce, altura, apoyo, d["cp"], d["cs"])
        for nombre, expresion, operacion, valor, unidad in [
            ("Fuerza", "superficie × Pd", f"{n(superficie)} × {n(pd)}", f, "kN"),
            ("Fuerza con exposición", "F × Ce", f"{n(f)} × {n(ce)}", fe, "kN"),
            ("Momento", "Fe × altura del centro", f"{n(fe)} × {n(altura)}", m, "kN·m"),
        ]:
            simbolo = {"Fuerza": "F", "Fuerza con exposición": "Fe", "Momento": "M"}[nombre]
            ambiente.append(((f"{nombre} {eje.upper()}", f"{simbolo} = {expresion}", valor, unidad),
                             [formula(nombre, expresion, operacion, valor, unidad)]))
        for nombre, coef, valor in [("Presión", "cp", p), ("Succión", "cs", s)]:
            detalle = (formula(nombre, f"M × {coef.capitalize()} / altura de apoyo",
                               f"{n(m)} × {n(d[coef])} / {n(apoyo)}", valor, "kN")
                       if m else f"{nombre} = 0 kN porque M = 0 kN·m.")
            expresion = f"M × {coef.capitalize()} / altura de apoyo"
            ambiente.append(((f"{nombre} {eje.upper()}", expresion, valor, "kN"), [detalle]))
        for signo, columnas in [("+", (("presión", p), ("succión", s))),
                                ("−", (("succión", s), ("presión", p)))]:
            filas = []
            for puntos, (tipo, fuerza) in zip(("A1 y B1", "A2 y B2"), columnas):
                filas.append(formula(f"{puntos} (cada uno)", f"{tipo} / 2",
                                     f"{n(fuerza)} / 2", fuerza / 2, "kN"))
            a, b = (fuerza / 2 for _, fuerza in columnas)
            apoyos.append(((eje.upper() + signo, a, b, a, b), filas))
    return verticales, ambiente, apoyos


# Fórmulas renderizadas e incluidas para funcionar sin dependencias externas.
IMAGENES_FORMULAS = {
    # W=\frac{m\,g}{1000}
    'masa × g / 1000': (
        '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'
    ),
    # W=S\cdot 0{,}2
    'superficie × 0,2': (
        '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'
    ),
    # W=S\cdot 1{,}5
    'superficie × 1,5': (
        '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'
        'itf6D4Cd6HOXY8oYAAAAAElFTkSuQmCC'
    ),
    # W=S\cdot 2{,}5
    'superficie × 2,5': (
        'iVBORw0KGgoAAAANSUhEUgAAAGkAAAASCAYAAABYZ/A4AAAAOnRFWHRTb2Z0d2FyZQBNYXRwbG90bGliIHZlcnNpb24zLjEwLjgs'
        'IGh0dHBzOi8vbWF0cGxvdGxpYi5vcmcvwVt1zgAAAAlwSFlzAAAP/gAAD/4BstaVKgAABkpJREFUeJztmW1IU20Yx/9nzpxtOhOX'
        'vaibb4usSKHwU9ORkL0QwfogfVBjSfVBFBUSKhVKksJwUFCIynpF7EMigabLDCIGfQiEwEQlCrZeJo5cvrT2fz558rTtcfOl5/nQ'
        'Dw7sXOd/X9d1dnGu+77PEUgSf/lfI/uvE/jL0ohF8nq9EAQBGo0moNDpdCI6OhqCIODmzZsBNWVlZRAEATdu3FibbIPw6tUrlJaW'
        'IiMjA9HR0VAqlUhPT0dhYSEaGxsxNTW14hgulwttbW0wmUzQ6/VYv349YmNjkZubC4vFgh8/foTlT6fTQRCEgMemTZskWrn4Qy6H'
        'SqWC2+0O6LSlpQWzs7MAEPCmHQ4H7t69C41GA7PZHFbCy8Xn86GqqgoWiwUKhQIHDx7EsWPHIJPJMDo6ioGBAfT396OiomLFsbq6'
        'unD27Fls3LgRRqMRJpMJLpcL3d3dqKysxKNHjzAwMICoqKiw/NbX1/vZVCqV1MBFJCUlEQC/f/++2MypqSnGxsYyJSWFAFhTU8Pf'
        'OXfuHAHw0qVLftfWiqamJgLg/v37+eXLF7/r09PT7OnpWZVYNpuNjx8/ptfrldjdbjezs7MJgM3NzSH702q1/O3vD4pEtWvXLgKg'
        'w+GQiK5cuUIA7OjoIACeOnXKL1G1Ws2YmBhOTk6GnOhKSUxMJAC+e/fuj8UMxP379wmAR44cCXlMOEWSL36q4uLiAABut1vsi3Nz'
        'c7BYLNDr9SguLkZZWZlfS7x9+zbcbjeqq6uxYcOGsB735eLxePDp0ycAQGRk5B+JGYyF+HK5fAmlP52dnRgfH4dCocDOnTuRn5/v'
        'dz8Srwt/8OIidHR0wOl04vLly5DJZFCr1ZI5aX5+HhaLBevWrUNVVVXQZFpaWsKawHU6HUpLS4NeVyqVSE1NxcTEBA4fPozy8nIc'
        'OHAAqampIccAgJGREczMzCAjI8N/LgiR9vZ2AEBhYWHYY4uKiiTnycnJaG9vR0FBwS/j4seqpKSEAPj06VOSpNfrZXp6Ordu3cq5'
        'uTmSZFpaGvfu3SuOaW9vJwCazeaQHu9Qj7y8vCXbgN1u57Zt2yTjNm/ezJKSEg4NDYXUSnbs2EEAHBwcDEn/OxaLhQCYk5PD+fn5'
        'kMc1NDTQZrPR6XTS4/FweHiYp0+fpiAIjIqK4uvXr0WtpEgVFRUEwK6uLpLkw4cPCYDXr18XNTk5OczMzCRJ+nw+ZmVlUSaTcWRk'
        'ZFk3uVJ8Ph9fvnzJuro6Go1GKhQKsWDnz59fcvxKivTgwQPKZDJu2bKFExMT4ScfgOrqagLg0aNHRZukSA0NDQTA1tZWkmR2djbj'
        '4+M5PT0tavLz86nRaEiS3d3dBECTybQqCa4G3759E29UEAQ6nc5/1Q8NDbGnp4dfv34NK86dO3cYERHB5ORkjo6OriRlCaOjowTA'
        '+Ph40RZ04dDb24s3b96goaEBSqVS1KjVanHOunr1KgCgtrZ2yd672nNSMFQqFZqamtDS0oKfP3/i/fv3SExMDKo3GAxhx2htbcWZ'
        'M2eg1Wrx7Nkz6HS6sH0EY+Flgsfj+WVcXEWr1UoAvHjxIvPy8qhSqehyuSSVLi4uJgDabDZxjxIKazEnBePjx48EwIiICH7+/HnZ'
        'fgJhsVgoCAIzMzP54cOHVfVNkr29vQTA7du3izZJkRbaV25uLgGwqqrKz0l5eblE09/fv+qJLsW9e/fY19dHn8/nd83hcNBoNBIA'
        'T548uapxFzbPWVlZfnvJQCwsxOrr6yX2t2/fSqaQBSYmJpiRkUEAbGxsFO0Bl+B2uz3oklqtVouaPXv2SJeKf4i2tjYMDg4iKSkJ'
        'BoMBKSkpmJmZwfj4OPr6+jA/P4/jx48Hfce4HKxWK2prayEIAoxGI27duuWniYuLQ2VlpXju8/kA+O/jOjs70dzcDIPBAK1Wi5iY'
        'GIyNjeHJkyeYnZ3FoUOHUFNT82vA4koODw+L7SbYkvratWuiZmEV+Kex2+2sq6vjvn37qNVqqVAoqFAomJaWxhMnTohbiNWkvr5+'
        'yRat1WolY3bv3k25XM6xsTGJ/fnz5ywqKqJer6daraZcLmdCQgILCgpotVr9OoRA/v2etBZMTk4iISEBZrMZra2tK/L193vSGvHi'
        'xQtERkbiwoULK/b1D2FHJjZSn14AAAAAAElFTkSuQmCC'
    ),
    # W=S_{\mathrm{puertas}}\,q_{\mathrm{nieve}}
    'superficie de puertas × carga de nieve': (
        'iVBORw0KGgoAAAANSUhEUgAAAKkAAAAXCAYAAABwFW8qAAAAOnRFWHRTb2Z0d2FyZQBNYXRwbG90bGliIHZlcnNpb24zLjEwLjgs'
        'IGh0dHBzOi8vbWF0cGxvdGxpYi5vcmcvwVt1zgAAAAlwSFlzAAAP/gAAD/4BstaVKgAACxRJREFUeJztmn9QlFUXx7+7wC4LLMuP'
        'FkoYEQglIUwQHafBlTRpjDQSTI1kMxOm2GHkdz8kKhuYphJnpBYq0BnLStIY+iE5DmhDjjQWM4RBlCtT46KBwqisLOx+3z98eV4e'
        'd5HlfQVfjc/Mzuxzz7nnnnv27HPvuc8jIUlMM83/MdKRL8PDw5BIJFCr1XYVu7u7oVAoIJFIUF5eblfnueeeg0Qiwa5duybH2zE4'
        'fvw4tFot7r33XigUCri7uyM0NBSPPPII3nzzTfT19U2pP9PcZDgKDw8Puri40B4FBQUEQADcvn27jfzs2bOUy+VUq9UcGBiwa+Nm'
        'Y7FYmJWVRQB0dXVlUlISc3JymJeXx8cff5weHh6USqW8dOnSlPgzzeQgStLAwEACsEmyvr4+enp6cubMmQTA3NxcG0MjSfzGG29M'
        'rsejKC0tJQAuW7aMf//9t4388uXLrKurmzJ/ppkcREl6//33EwCNRqNIqaSkhABYXV1NANy8ebNI3t/fT5VKRaVSyQsXLky+1//G'
        '39+fAPjbb79N2Zi3ExaLhRUVFYyJiaGrqyt9fX2ZmprK3t5eRkVFUS6X02w232o3x0U6eun38vICAPT39wttg4OD2LlzJ2bPno2N'
        'GzfC2dlZJAeAiooK9Pf3Y8uWLfD29p6kjYmYK1eu4Ny5cwAAFxeXKRnzdmJoaAirV69Geno6zGYzXnjhBaxZswZ1dXVISUlBR0cH'
        'IiMjb4vYOY++GEmw0UlYXV2N7u5ubN++HVKpFCqVSlSImM1m7Ny5EzKZDNnZ2WMOVFZWNqECZtasWdBqtWPK3d3dERwcDIPBgEcf'
        'fRQ6nQ4JCQkIDg52eIw7mezsbHz11VcoKipCcXExJBIJAGDr1q2YN28ezGYzYmJibrGXDjL6tpqWlkYA/O6770iSw8PDDA0NZUBA'
        'AAcHB0mSISEhjI2NFfpUVVURAJ999tkb3rKDgoKEwsuRj0ajGXcZOHHiBOfMmSPqd8899zAtLY1Hjx6d6Kpyx/Dzzz9TIpFwxYoV'
        'duXx8fEEQL1ePyG7aWlpTEhIuBkuTghRko5Uyvv37ydJ7tu3jwD47rvvCjrz589nWFgYSdJqtXLu3LmUSqXs6OiYQrf/g9VqZVNT'
        'E4uKihgfH09XV1chYV9++eVb4tONSEhIYFpa2qSOsWnTJgIY84+akpJCAGxubp6Q3b6+vimtOUYQJWlxcTEB8IMPPiBJPvDAA/Tx'
        '8eHly5cFnaVLl1KtVpMka2trCYBr1qyZQpdvzKVLl5iTk0MAlEgk7O7uvtUukaSwEk1FkgYEBFCpVNJisdiVL168mC4uLrx69eqk'
        '+nGzEO1JRxdOhw4dQktLC4qLi+Hu7i7oqFQqYc/61ltvAQAKCwvH3Vbc7D3pWHh4eKC0tBRlZWWwWCzo6uqCv78/AGDp0qUICwuD'
        'p6cndu/ejeHhYaSmpmLHjh2QyWSCTnh4OPR6vWAzIyMD7e3taGxsBACQxI4dO/D+++/jzz//RHBwMLKyspCRkSH0GRnL29sbu3fv'
        'hlqtRmxsLOrr6wEAe/bsAQA0NDTg6tWrKCkpQWtrK6xWK6Kjo/H2228jOjpasHfs2DEUFBSgtbUVTk5OCAsLg16vx4IFC0TzHxoa'
        'wtmzZxEeHg6pVFQXAwB6enpw8uRJzJ07F3K5XOTvnDlz4OfnJ8x9w4YNeOedd+DsfC1NtFoturu7cejQIYfiUFlZiZdeeglGo1FU'
        'oD3//PNoa2vD0aNHHYql6E66Z88eAuC2bduo0Wjo4eHB3t5eUVZv3LiRAHjkyBHhjNIRJmNPOhZ//fUXAdDJyYnnz58X2jUaDZVK'
        'JdPT03nq1CnW1tbyrrvuYmFhoUgnPT1dZC89PV3kz7Zt2xgaGsq6ujqePn2a+/fvp7e3N6uqqkR2PDw8mJWVxV9//ZVtbW3s6+tj'
        'fHw8165dS6PRSKPRyMHBQdbU1PDzzz9nR0cHf/nlF2q1WqrVavb19ZEkh4aG6OXlxZycHHZ2drKjo4OffvopW1pabOY+PDxMFxcX'
        '+vn52Y1NdnY2AXDTpk2ido1GQ09PTxYUFLC9vZ1ffPEFZTIZP/zwQ0Hn+j3peHG4ePEi5XI5a2trhT5ms5m+vr6srKx0OJaiJB1Z'
        'vhctWkQAzM7OtpmkTqcT6Rw+fNhuMCaTvXv3sr6+nlar1UZmNBqFwuCZZ54RyTQaDUNCQkTLYHl5Od3c3ITzwvGS9MqVK1QoFDxy'
        '5IhI5/XXX2d0dLRorPvuu8/GR0eW++HhYSqVStbU1JAke3t7CYCNjY037DdCZGQkAfCbb74Rtev1ekokEgLgrl27RDKNRsOYmBhR'
        'W2JiItetWydcj05SR+PwxBNPMCUlRbiura2lXC7nxYsXHbZh9wjqxIkTYx4pqVQqQWfBggVYvny5jc5k89FHH6GhoQGBgYFYsmQJ'
        'Zs6cCZPJhNOnT6O+vh5msxnJycl23zFYtGiRaBl88MEHMTAwAIPBgNmzZ487dltbG0wmEx577DHhWAe49u7D6OUTAGJiYkQ6Y2Ew'
        'GFBUVITjx4/j/PnzsFqtGBgYQFdXFwDAx8cHWq0WCQkJWLZsGeLj45GcnIxZs2bZtffiiy/iqaeeQlJSEtatWwd/f398//33MBgM'
        'iI2NRXNzs2grMcK8efNE1zNmzEBnZ+f/FIenn34a69evR39/P1QqFT7++GMkJibCy8sLP/74o0M27CbpiPGAgAAb50aSFAAKCgrs'
        'TmCyKS0txddff42GhgY0NTXhwIEDAK4FNTk5GVqtFg8//PB/ZVsqlYLXvRg2NDQkfLdarQCAgwcPIiQkxKbvaEbv5W9EYmIi/Pz8'
        '8N577yEwMBAymQyLFy+G2WwWdKqrq7F161bU19fj22+/xSuvvILPPvsMq1evtrG3YcMGXLhwAWVlZfjkk09w9913Y9WqVfjyyy/x'
        '0EMPwcnJySYhAduHIhKJRJjv9Tgah5UrV8LNzQ01NTVISUlBXV0d9u3bNyEboiSNjIy0+YGuJzc3F7m5uTfUmWwWLlyIhQsX4rXX'
        'Xptw3+bmZlitViEIP/zwAxQKhfAQwM/PD0ajUdSnpaUFSqUSABAREQG5XI4zZ85gxYoVEx5fJpPBYrEI1729vTh16hTKysqEP1ZX'
        'Vxd6enps+kZFRSEqKgp5eXlISkpCVVWV3SQFgMzMTGRmZoraTCYT2tvbER4eDjc3twn7PhpH4yCTybB27Vrs3bsXUqkUCoUCK1eu'
        'nJAN5zEldyjnzp2DTqeDTqdDZ2cnXn31Veh0OuEusnz5cmRmZuLgwYOIiIhAVVUVfv/9d8yfPx/AtdOD/Px85OfnAwDi4+NhMplw'
        '8uRJ9PT0IC8v74bjBwcH4/Dhw/jjjz+gUqmgVCqhVqtRWVmJoKAg9PT0ID8/HwqFQuhjMBig1+uxatUqBAYG4syZM/jpp5+wfv36'
        'Cc29tbUVFovlpjxpmkgcUlNTERcXh97eXjz55JNCrB224dBO/A5Bo9Fw8+bNzMrKopeXl1Dpjz4vNJvN1Ol09PX1pY+PDwsLC7ll'
        'yxab04by8nJGRERQJpPRx8eHcXFxQqEzMtb1BRhJGgwGLlmyhO7u7gTAhoYGNjY2Ci98hIeH88CBAwwKCmJJSQlJsru7m0lJSZwx'
        'YwZlMhkDAwOZlZVFk8k0ofnr9XoCYFlZmd3YjHeqYe+J03hxGCEkJIQA2NTUZCMbz4aE/Oe8mW/vDPSfREZGBioqKnDs2DHExcXd'
        'anccxva0d5o7Fr1eD5K3VYIC00k6zW3AP2q5n+b2ZPpOOs3/Pf8CtHNJR2Lre64AAAAASUVORK5CYII='
    ),
    # R_{A1}=R_{A2}=R_{B1}=R_{B2}=\frac{W}{4}
    'carga / 4': (
        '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'
    ),
    # q_{\ell}=\frac{W}{L}
    'carga / perímetro': (
        'iVBORw0KGgoAAAANSUhEUgAAADwAAAAcCAYAAAA9UNxEAAAAOnRFWHRTb2Z0d2FyZQBNYXRwbG90bGliIHZlcnNpb24zLjEwLjgs'
        'IGh0dHBzOi8vbWF0cGxvdGxpYi5vcmcvwVt1zgAAAAlwSFlzAAAP/gAAD/4BstaVKgAABHtJREFUeJzdmF9IU28Yx79n63RGFHMu'
        'baHNpBt1TqVBMAjyD4VBN4GDiIGyVASvnBQsxLrpzlLaiHVhIHLoJsggKuhqVLuIjUFFFyIUiCNNyxybujW+XcTOj9OsLdvstz6w'
        'i33P8xye533O+77P+4IlyoULF9ja2qrSZmdnqdFo2NXVpdJfvHhBAHz16hU1KFHKysqwtram0q5fvw5RFLG6uqrSx8bG0NnZCavV'
        'il07GGNBMRgM+PLli/J/aWkJU1NTGBgYQDAYVPS5uTk8ePAAT58+BQD8MxX2+Xyw2+3o6OhQVfjGjRtoaWlBe3v7d2En510hkWWZ'
        'u3fvJknG43EajUY+fvyYgUCAlZWVJMnl5WXu2bOHd+/eVfxKusLJZBKbm5uYnJxEVVUVOjs7odfrlU/91q1bqKyshMPh+M/xr5Sn'
        'AGRW3oWFBdbW1nJ6epok+e7dOwLg58+feeDAAd68eVPlV7IVNhgMAIA7d+4gnU7j3LlzAAC9Xg8A8Hq9SKVScLlcascfRy6dTvP2'
        '7du02WzU6XQ0Go10Op1cWVlhU1MTJUliMpncmTL+gmg0SgAsKyvj+Pi4on/9+lXRR0ZGsvxUCSeTSZ45c4YAaLVaOTw8zP7+fur1'
        'era3t1OSJNpstqInkw/r6+sEQIPBwFgspnq2d+9e6nQ6Li4uZvmp9mG3242HDx9idHQUV69ehSAIAIChoSE0NzcjmUzCZrNt6xOc'
        'mJjIagh+xeHDh9HT0/PT5zqdDiS3fBaLxX7+4kzmkUiEgiDw1KlTW45oW1sbAdDv9yvax48f6XQ62dvbm7MiNTU1BJD378SJE3nW'
        '+vdQEna5XATAQCCwpaHD4SAAvnz5UtH6+vro8XgoSVJRgisGSsJVVVXct28f0+n0loZ2u52iKHJjY4Mkubm5SYPBwGfPnrG2tnZn'
        'oi0AuwAglUohGo2irq4OGk32TrW8vIxwOIyGhgZIkgQAeP78ORoaGhAKhXD8+PFfzkegsHM4s7ZsC/L7Ui6KotKS/Yjb7SYAulwu'
        'Rbty5QovXrzI1tZWzszM5BzZ/90cbmxsJAA+evRIZeD3+ykIAgHQ5/Mp+unTp+nxeFhdXc1UKlWU4IqBkrAsywRASZLY3d3NS5cu'
        '0W6302Qy8dixYwTAYDCoOFosFtbX16s2/b/JyZMnefbs2Zx2qsbD6/XyyJEjFEWRhw4d4uDgIBcXF2mxWKjVahmPxxXbiooKms1m'
        'JhKJwke/DcrLy3nt2rWcdjkPD4lEglqtlhaLRaWbTCbVsetvkjkwPHnyJKdtzsPD69evkU6nVR3WvXv38OHDB0iShLdv30KW5e2v'
        'mgUgHA4DQF5dYM4rnkgkAgA4evQogO9bmCzLkGUZly9fxsGDBzE5Ofkn8f4x4XAYZrMZ+/fvz2n72wmLooj79+8DAM6fP/8ncRaM'
        'UCiUf4+/A1Os6OS7YJElfAGQ4f379/j06VPeFS7Za9oMmQVLkiS8efNG0QVBgMViybL/ZxJua2tT6dXV1Zifn8+yF8ifnKL/Ub4B'
        '7o1pXRyCuloAAAAASUVORK5CYII='
    ),
    # q=\frac{W}{S}
    'carga / superficie': (
        'iVBORw0KGgoAAAANSUhEUgAAADYAAAAcCAYAAAAqckyNAAAAOnRFWHRTb2Z0d2FyZQBNYXRwbG90bGliIHZlcnNpb24zLjEwLjgs'
        'IGh0dHBzOi8vbWF0cGxvdGxpYi5vcmcvwVt1zgAAAAlwSFlzAAAP/gAAD/4BstaVKgAABDhJREFUeJzVmN0r838Yx9+be/eWaIZG'
        'lpBC5ikT7UAeVlKcKMqBIkqK0igOSP4ADEMcUJIcOVDiYEXKw4FEnCHzEJo8L0+b9b4PftnvN7Zxi/3mVTvY9bmub5/3dX0+3+va'
        'QC+mqqqK2dnZDrbt7W0KhUIWFxc72JeWlgiAm5ubJEkhvJiAgADc3t462Do7OyESiXB9fe1g7+joQH5+PhITEwEAvzy1yc8gk8lw'
        'c3Nj/352dobR0VHU1NRgeXnZbt/d3cXU1BQMBoPd9qMq1tfXB7VaDY1G41Cxrq4upKSkIDc3999gj12YTzA+Ps7fv3+TJO/u7hgU'
        'FMTZ2VkuLCxQLpeTJM/Pz+nr68uJiQmHWK+vmMViwdPTE4aHh6FQKJCfnw+pVGo/ogMDA5DL5SgpKXEM9ngZ/oKXN93x8TGjoqI4'
        'NjZGkjQajQTAq6srhoSEsLe3902sV1dMJpMBAEZGRmCz2VBaWgoAkEqlAAC9Xg+r1YrKysq3wa+V2mw2Dg0NUaVSUSKRMCgoiGVl'
        'Zby4uGBSUhLFYjEtFsv3l4vkyckJATAgIIA6nc5uf35+tttbW1udxjoIs1gsLCwsJAAmJiaysbGR1dXVlEqlzM3NpVgspkql+lYx'
        '/+Xh4YEAKJPJaDabHdb8/PwokUhoMpmcxjr0sYaGBkxPT6OtrQ3t7e0QCAQAAK1Wi+TkZFgsFqhUKpdHp7u7+03jdEdkZCQqKipc'
        'rkskEpB0umY2m90//EXh+vo6BQIB8/LynGYgJyeHADg4OOgywxEREQTw4U9WVtbfl/GD2Cum1+tBEi0tLU4TEBwcDABITU11maT9'
        '/X33WfQkLwoVCgX9/f1ps9mcZkCtVlMkEvHx8fHbsvyV/AIAq9WKk5MTxMXFQSh82wHOz8+xtraG+Ph4iMVil0n6yjv2cr8/DfnP'
        '61MkEtnHlNc0NDQQACsrK91myZvumP0oJiQkEABnZmYcHAYHBykQCAiAfX1937aRr8YubHx8nAAoFotZXl7OpqYmqtVqhoaGMj09'
        'nQC4vLz8f+6Vp6enrK+vZ0xMjH14yMzMpMFgeOPr0KD1ej2jo6MpEokYHh7O2tpamkwmKpVK+vj48O7uzmMiXnN0dMTQ0FAWFBRw'
        'YWGBRqORKysrbG1t5fz8/Bv/d4fg+/t7+vj4UKlUfsd+P0xzczODg4NptVo/5P/uELy1tQWbzeZ24vAEl5eXeH5+xt7e3of83xW2'
        'vr4OwH1j9gR1dXUIDAxEbGwsUlJSoNVqsbq66tL/xwhLSkrCzs4OFhcXUVRUhLm5OWRkZKC/v9+pv4B0MWV6OSSRlpYGoVDotHJe'
        '/UPTHSRxf38PuVzudN2r/357oaysDHFxcdBoNAgLC8Ph4SF0Oh0ODg4wMjLiNOZHCFOpVJicnERPTw/MZjMUCgWysrKwsbGBmJgY'
        'pzE/9o69xx/wE6x1kg7s1AAAAABJRU5ErkJggg=='
    ),
    # P_d=\frac{\rho\,v^2}{2\cdot1000}
    'v² × ρ / (2 × 1000)': (
        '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'
    ),
    # F=S\,P_d
    'superficie × Pd': (
        'iVBORw0KGgoAAAANSUhEUgAAAEsAAAAUCAYAAADFlsDIAAAAOnRFWHRTb2Z0d2FyZQBNYXRwbG90bGliIHZlcnNpb24zLjEwLjgs'
        'IGh0dHBzOi8vbWF0cGxvdGxpYi5vcmcvwVt1zgAAAAlwSFlzAAAP/gAAD/4BstaVKgAABHlJREFUeJztWF9IU30Yfs7+5NYG6YVK'
        'MztNQyGMmoF1pYwR9uciGEMvvPCE3gp6MpIS7aJgF13YRUGEd4Ia0Y042AiGyGFFMQZepSNRRCsrFukUxfN0Ucdvc1se/9QX39cD'
        'v4v93vd53/f5nd/7nnEEksRf6IJh64bX64UgCDnXuXPnfnuRkUgEkiTh+PHjsFqtsNlsKC8vx4ULF3D37l0kEomc3Gx6Dh06hFOn'
        'TuHevXtYXV3VXYew9WaVlpZibm4O3d3dMBqNGQSXy4UrV67oV7oHqKoKWZZx//59WCwWXLx4EWVlZTAYDJiamsLz58+RTCbx5csX'
        '2O32rDE0PV1dXcjLywNJzM7O4smTJ0gmk2hsbMTQ0JC+gpiChYUFAqDT6eSfAL/fTwD0eDxcXFzMsC8tLXFkZCQnX9NTUlKSYRsf'
        'HycACoLAT58+6aon7bBGRkYIgI2NjbrIvxrFxcUEwMnJyV3xNT1erzfDpqoqzWbzjuKnzaxXr14BAGpqanbXN/uI5eVlvH//HgBg'
        'Npt3FUPTc/bs2Qzb9PQ01tfXceDAATgcDl3xTKk/Xr9+DQCIRqO4fft2mqMgCLh582bOwvv6+n46aLfi2LFjkCQpp91ms8HpdGJ6'
        'ehqXL19GW1sb6uvr4XQ6defQ9Gx9Ka2srKC9vR0A4PP5YLPZ9AVMvWZFRUUEkHWJovjTKyqKYk5utlVXV7fttX/58iUrKyvTeIcP'
        'H2ZzczPHxsa25Wt6rl+/zt7eXnZ3d1OSJDocDgJgdXU1P378+NMYg4ODLCgoIJkys2ZmZgiALpdr2yJ+J1RVpaIo7OnpodvtpsVi'
        '2Ty4W7du5eRpelKXyWRiYWEhPR4PHz16xLW1tW3z37hxg263m2TKYT19+pQA2NLSsg8Sfx2+fv3Ka9eubb7J3r17l9VP09Pa2rqn'
        'fPX19ZRlmSS5ObO0YVhdXa2vf7dgv2dWLtjtdvj9fvT19WFjYwMzMzMoLi7O8NuNnomJCXR0dEBRFIiiiMePHyMWi6Gpqem7g3aC'
        'Ho+HAPjixYtdPYFfMbNyYW5ujgBoNBr54cOHrD6ankgkoitmPB5nfn4+ZVnmmzdvGAqFWFFRQQCcmJgg+aMNVVVlfn4+jUYjk8nk'
        'rkXsFwYGBhgMBqmqaoZtYWGBbrebAHj16tWs/FQ9y8vLunJeunQp4/9YZ2cnLRYL19fXSf5ow3g8jkQigaqqKlit1h23xn6jv78f'
        '4XAYR44cQW1tLY4ePYqVlRW8ffsWwWAQa2tr8Pl8ePDgQVa+pufEiRM4ePDgtvnm5+cRCASgKEravtlsxsmTJ2EyfZ9WJmDv82q/'
        '4ff7MTo6inA4DEVR8OzZMwCAw+GAz+eDJEk4f/58Tr6mx+Vy6coXi8UgCEKGfzQaxenTp//Z2GGH/CcRCAQIgJ8/f97ci0ajFASB'
        'Dx8+3NzL+ETzf8SZM2dgtVohyzLi8ThCoRAaGhpAMv22/QsP8o/E8PAwRVFkXl4ea2pqeOfOHRoMhrQXRMb3rL/Ijb9tuAN8A43x'
        'DZ5s24rzAAAAAElFTkSuQmCC'
    ),
    # F_e=F\,C_e
    'F × Ce': (
        'iVBORw0KGgoAAAANSUhEUgAAAFUAAAAUCAYAAAD88XGTAAAAOnRFWHRTb2Z0d2FyZQBNYXRwbG90bGliIHZlcnNpb24zLjEwLjgs'
        'IGh0dHBzOi8vbWF0cGxvdGxpYi5vcmcvwVt1zgAAAAlwSFlzAAAP/gAAD/4BstaVKgAAA31JREFUeJztmM1LMlEUxp9ptJpclBVW'
        'C3GiTVAEGoYLwUBwYURQQaugVQQRQQVCtZA2tQyDIKJ/oGUugihoUwh9gNEqCCqMISWYRchY5nlXDfmR3hntjaAfXJA755x5zvXc'
        'M3eGIyLCHxWlKndieHgYHMd9OVwu10/oLEolND88PCAYDMLlcqG1tRXV1dVobGyE2+3G2toaEokEsx4ut1KtVitisRiWl5fB83ye'
        'g91ux9DQEPMN/gflal5dXcXKygoURYHD4UBvby+ampogSRIODw/x+PgIs9mMeDwOg8FQWhB9QpIkAkDt7e30WyhX89TUlOp/enqa'
        'dz2dTtPOzg653W7mmFmLGg6HCQCNjY3pEvgTlKN5Y2ODAJAoipRIJIraJpNJ5rhZPfXs7AwA0NfXx7z1fhq9mp+enhAIBMBxHHZ3'
        'd9Hc3FzUXhAE5thZDeL8/BwAcHl5iWAwmGXIcRwWFxdhNBqZg+eyvr4OWZaZ7UVRxMTERFEbvZpDoRCSySRGR0fhdDqZNTHxuWwt'
        'FgsBKDhsNpvm7ZWLzWb7Mn6h4fF4SsbUq7mzs5MAUDgcLjuvXNRFvb+/JwBkt9srfpPvQq/ml5cXdeGfn58rrkvtqR+9yeFwVHYr'
        'fCN6NcfjcQBQz6KVRu2pWgVKkoSlpSXs7e3h9fUVHo8Hm5ubsFqtX/pUuqfqXVSTyQQAeHt7QyqVQk1NjSb/krl/lKzX6yUAFIlE'
        'Spb33d0dtbS00NzcHF1fX9PV1RX5fD7q7+8v6lfpnqpFcy6iKDL31Pf3d/U3S+4gIspkMtTQ0EA8zzOdx/x+P83Pz2fNRSIR4nme'
        'UqkUc2LloFVzLqFQSD2jRqPRgjYnJyfk9/tJURR1jiV3EBHd3NwQAOru7i4pJhaLEQASBIFMJpM6BEEgo9FI6XRac4J60KK5EJlM'
        'hiYnJwkAVVVVkc/no5mZGQoEAjQ+Pk4dHR0EgJxOp+rDmrtBa2+KRqOoq6tDNBrNu2YwGAq+e38H5T5YOY7D1tYWRkZGsL29jUgk'
        'guPjY9TW1qKtrQ1dXV1YWFjA4OCg6sOcu9Z/+ODggDiOI1mWdVXIb4Y1d82LKssyWSwWGhgYoIuLC7q9vaWjoyOanp7W1dt+E6y5'
        '531PLUV9fT329/ehKAq8Xi96enowOzsLs9ms6f34N8Kae9731D/KR3Ol/lGaf4J+O4Kp9mo3AAAAAElFTkSuQmCC'
    ),
    # M=F_e\,h_c
    'Fe × altura del centro': (
        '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'
        'vjQAAAAASUVORK5CYII='
    ),
    # F_p=\frac{M\,C_p}{h_a}
    'M × Cp / altura de apoyo': (
        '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'
    ),
    # F_s=\frac{M\,C_s}{h_a}
    'M × Cs / altura de apoyo': (
        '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'
    ),
    # R=\frac{F_p}{2}
    'presión / 2': (
        'iVBORw0KGgoAAAANSUhEUgAAADgAAAAhCAYAAACMX2hNAAAAOnRFWHRTb2Z0d2FyZQBNYXRwbG90bGliIHZlcnNpb24zLjEwLjgs'
        'IGh0dHBzOi8vbWF0cGxvdGxpYi5vcmcvwVt1zgAAAAlwSFlzAAAP/gAAD/4BstaVKgAAA9VJREFUeJzdWE1IMl0UfhwKiRRNF1oY'
        'mbgIN5FlyyT6IdpEgas2EZVFtAkCEcJqJUQUEQRChOtqW7QoAgmispygnWDiQpDAAUOIhjnf4sP5PtPxp9dK3wfuYu59zvU8c865'
        '5zoyIiL8xWB+24FSMDo6CplMljNCoVBRW1ktRFCn02F+fh4LCws58zKZrKBt3Xc6VgnEYjEkEgn09fVBr9eXbV/1KXp/fw8A6O7u'
        '/pJ91UcwGAwCAAwGgzjX1NSEWCxWkn3V1+DIyAgaGhqwubkpzsnlcrS2tpZkXxMRdLlcMJvNX7KvaoHRaBSvr6+wWq0FeQ6HAwzD'
        'IBKJIJFIwO/3w263A6jyQyZzwHR1dRXksSwLi8WC29tb7O3twev1ims5AicmJnIaqlarhc1mg8/nA8/zFZYhjWAwCJPJBLVaLclJ'
        'p9NIpVJwu90AAIvFgmQy+R+BPsFgMBAAcrlc5PF4aHV1lSYnJ0kulxMAcjqdn01+FTc3N9Tf3y8+Hx0d0czMjPicJTAejxMA0uv1'
        'ORudnZ0RAKqrq6NUKvWNLpcHn89H7e3t9P7+ThzHkdVqpVAoJK5nHTKFmurQ0BAYhgHP80gmk1AoFH+YgJUBy7IYGxuDzWYDz/PY'
        '2NhAZ2enuJ4l8O7uDgDQ09OTs1EkEoEgCFAqlVlN97fx9PQEv9+P7e3tvOt5I/hZ4Nvbm3jRdblcRS+4Ozs74DiuZCeNRiOmpqZK'
        '5v8fLy8vMBqNkutZNxmdTodEIoGlpSVoNBoQEWKxGE5PT8FxHFZWVrC+vg6GKdxdjEYjotFoyU7a7XZcXV2VzC8LmWKMRqMEIO+o'
        'r6+nw8PDHz9AKgExFJn6czgcoH9PVySTSRwcHEAQBMzOziIcDn/PW/5GiDWY74BRq9WYnp4Gy7LY3d3F/v4+tra2im76kzVYFJlQ'
        'DgwMEAC6uLjICfPz8zMBoJaWFhIEoWhatLW1SaZ7vmG32/PuU84ekoOISBAEUqvVJJPJiOO4vD/W0dFBAOj6+rqEzK8eMAAQDofB'
        'cRzMZjNUKlXeSI+PjwMAjo+PK5g/5cHr9aK3txcqlQparRbDw8NiaUmBAQo3+AwyAk9OTirlb9m4vLyE0+lEIBBAIBBAc3MzBgcH'
        'C7ek306hPwHP86RUKsnn80lyqvr/YDGk02l8fHygsbFRmvSDL7zimJubI5PJROl0WpJTswLX1tZIo9EQy7IFeTUp0O12k0ajoYeH'
        'h6LcmhO4vLxMWq2WHh8fS+LXlMDFxUVSKBR0fn5O8XhcHIW+MNSUQEhcxzwej6RNVX8X/Qz6wkf4fwCueoc47xDKNgAAAABJRU5E'
        'rkJggg=='
    ),
    # R=\frac{F_s}{2}
    'succión / 2': (
        'iVBORw0KGgoAAAANSUhEUgAAADgAAAAeCAYAAAB5c901AAAAOnRFWHRTb2Z0d2FyZQBNYXRwbG90bGliIHZlcnNpb24zLjEwLjgs'
        'IGh0dHBzOi8vbWF0cGxvdGxpYi5vcmcvwVt1zgAAAAlwSFlzAAAP/gAAD/4BstaVKgAAA61JREFUeJzVmE1IKlEUx/8jhVSKpgst'
        'DEVcBFELrZa56IM+VgVtalNBWUQEQTAFYUGLIIJoExhRm3a2CooWRSBB0BcuWiWEzUKQyAFDCGXOW7ynvHnqzFTW0x/czb3n3Dln'
        'zjn3XC6oBOjp6SEAWeP+/l5WlyEiQpFjMpkwOTmJqamprHmGYSR1y77TsELAcRyi0Sja2tpgNps/rK/6BpsKys3NDQDA5XJ9Sr/o'
        'I3h7ewsAsFgsmbnq6mpwHKdIv+hrsLu7GxUVFVhfX8/MqdVq1NXVKdIviQiyLAuHw/Ep/awaHBgYAMMwomE0GtHS0gKfz4dUKvVl'
        'o5USDofx8vICp9MpKbezswOn04nGxkb09vaKF//tGxaLhQAQy7Lk9XppaWmJhoeHSa1WEwDyeDyFbnN58fv9BIBisVhemdfXV2po'
        'aKBkMklElCUrcjASiRAAMpvNWRudnJwQACorK6N4PP516xWwsLBAdrtdUiYej5PVaqXZ2dmcjV/k4NHREQGgvr6+LMFUKkUqlYoA'
        '0PPz89csLzDxeJwODg6oqamJ9vf3RWuiGry+vgYANDc3Z+X509MTBEGAVqsVHdn/m8fHR2g0GgwNDaGzsxPv7++iddEpmm6q/zr4'
        '9vaWuSaxLCt7Pdrc3ATP84qNtNlsGBkZUSz/N6urq7i6ukJlZSVcLhdGR0dF66I+aDKZEI1GMTMzA4PBACICx3E4Pj4Gz/OYn5/H'
        'ysoKVCrpC5DNZkM4HFZspNvtxsXFxcc8U0o6V8PhcM4bOwAqLy+nvb29H62rQpEJRbr+BgcHQb8PH8RiMezu7kIQBIyPjyMUCn3P'
        'X/5GMjWY64DR6/UYGxtDMBjE1tYWtre3sbGxIbvpT9agLOlQtre3EwA6OzvLCvPDwwMBoNraWhIEQTYtrFZr3nTPNdxud859PrJH'
        'rkF/UpEEQSC9Xk8MwxDP8zk/Vl9fTwDo8vJS1sFiQgUAoVAIPM/D4XBAp9PljHR/fz8AwO/3FzKBFLO2tobW1lbodDoYjUZ0dXVl'
        'ykoKFSDd4NOkHTw8PCyEvR/m/PwcHo8HgUAAgUAANTU16OjokG9H/zuFPksqlSKtVks+n09SruifLPKRSCSQTCZRVVUlLfhDP7zg'
        'TExMkN1up0QiISlXkg4uLy+TwWCgYDAoK1tyDi4uLpLBYKC7uztF8iXl4NzcHBmNRkUv2mlKxsHp6WnSaDR0enpKkUgkM+ReF0rG'
        'QeS5jnm9Xkm9on82TEOffL79Bb+c7gkXFHhXAAAAAElFTkSuQmCC'
    ),
}


class Tabla:
    def __init__(self, notebook, titulo, columnas, anchos, nota=""):
        panel = ttk.Frame(notebook, padding=8)
        notebook.add(panel, text=titulo)
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(0, weight=1)
        self.vista = ttk.Treeview(panel, columns=columnas, show="headings",
                                  height=8, selectmode="browse", style="Informe.Treeview")
        self.vista.grid(row=0, column=0, sticky="nsew")
        for i, (col, ancho) in enumerate(zip(columnas, anchos)):
            lado = "w" if i == 0 or col == "Fórmula" else "e"
            self.vista.heading(col, text=col, anchor=lado)
            self.vista.column(col, width=ancho, minwidth=ancho, anchor=lado)
        for orientacion, fila, col, borde in [("vertical", 0, 1, "ns"), ("horizontal", 1, 0, "ew")]:
            funcion = self.vista.yview if orientacion == "vertical" else self.vista.xview
            barra = ttk.Scrollbar(panel, orient=orientacion, command=funcion)
            barra.grid(row=fila, column=col, sticky=borde)
            self.vista.configure(**{("yscrollcommand" if fila == 0 else "xscrollcommand"): barra.set})
        self.vista.tag_configure("alterna", background="#edf4f8")
        self.detalles = []
        self.imagenes = {}
        self.detalle = tk.StringVar()
        caja = ttk.LabelFrame(panel, text="Fórmulas de la fila seleccionada", padding=8)
        caja.grid(row=2, column=0, columnspan=2, sticky="ew", pady=6)
        self.panel_matematico = ttk.Frame(caja)
        self.panel_matematico.pack(anchor="w")
        etiqueta = ttk.Label(caja, textvariable=self.detalle, justify="left", wraplength=600)
        etiqueta.pack(fill="x")
        caja.bind("<Configure>", lambda event: etiqueta.configure(wraplength=max(120, event.width-30)))
        if nota:
            ttk.Label(panel, text=nota, wraplength=580).grid(row=3, column=0, sticky="w")
        self.vista.bind("<<TreeviewSelect>>", self.seleccionar)

    def seleccionar(self, *_):
        seleccion = self.vista.selection()
        lineas = self.detalles[int(seleccion[0])] if seleccion else []
        self.detalle.set("\n".join(lineas))
        for widget in self.panel_matematico.winfo_children():
            widget.destroy()
        for linea in lineas:
            expresion = clave_formula(linea)
            if expresion in IMAGENES_FORMULAS:
                if expresion not in self.imagenes:
                    self.imagenes[expresion] = tk.PhotoImage(
                        master=self.panel_matematico, data=IMAGENES_FORMULAS[expresion])
                ttk.Label(self.panel_matematico, image=self.imagenes[expresion]).pack(
                    side="left", padx=(0, 10), pady=4)

    def cargar(self, datos):
        seleccion = self.vista.selection()
        self.vista.delete(*self.vista.get_children())
        self.detalles = []
        for i, (valores, detalle) in enumerate(datos):
            celdas = ["—" if v is None else format(v, ".6g").replace(".", ",") if isinstance(v, (float, int)) else v for v in valores]
            self.vista.insert("", "end", iid=str(i), values=celdas, tags=("alterna",) if i % 2 else ())
            self.detalles.append(detalle)
        if datos:
            item = seleccion[0] if seleccion and self.vista.exists(seleccion[0]) else "0"
            self.vista.selection_set(item)
            self.vista.see(item)
        self.seleccionar()


RUTA_IMAGEN = Path(r"C:\Users\Christian Rossi\Desktop\feina\Fuerza_Superficial.png")


def mostrar_geometria(panel):
    marco = ttk.LabelFrame(panel, text="Fuerza superficial", padding=6)
    marco.grid(row=0, column=2, rowspan=5, sticky="nsew", padx=(12, 0))
    panel.columnconfigure(2, weight=1)
    try:
        original = tk.PhotoImage(master=panel, file=str(RUTA_IMAGEN))
    except tk.TclError:
        ttk.Label(marco, text=f"No se pudo abrir la imagen. Comprueba el archivo:\n{RUTA_IMAGEN}",
                  wraplength=280).pack(anchor="center", expand=True)
        return
    lienzo = tk.Canvas(marco, width=300, height=230, highlightthickness=0, background="white")
    lienzo.pack(fill="both", expand=True)
    elemento = lienzo.create_image(0, 0, anchor="center")
    escala = None
    vista = None

    def ajustar(evento):
        nonlocal escala, vista
        factor = max(1, math.ceil(original.width() / max(evento.width, 1)),
                     math.ceil(original.height() / max(evento.height, 1)))
        if factor != escala:
            vista = original if factor == 1 else original.subsample(factor, factor)
            lienzo.itemconfigure(elemento, image=vista)
            escala = factor
        lienzo.coords(elemento, evento.width / 2, evento.height / 2)

    lienzo.bind("<Configure>", ajustar)


SECCIONES = [
    ("Cargas verticales", ("Concepto", "Total (kN)", "Cada apoyo (kN)", "Lineal (kN/m)", "Superficial (kN/m²)")),
    ("Viento", ("Magnitud", "Fórmula", "Resultado", "Unidad")),
    ("Viento por apoyo", ("Caso", "A1 (kN)", "A2 (kN)", "B1 (kN)", "B2 (kN)")),
]
NOTA_Y = "El criterio de reparto en Y está pendiente de definir en la plantilla."


def hojas_informe(datos, lugar, resultados):
    yield "Datos", ("Parámetro", "Valor"), [
        ("Localización", lugar), *((etiqueta, datos[clave]) for clave, etiqueta, _ in CAMPOS)]
    for (titulo, columnas), filas in zip(SECCIONES, resultados):
        yield titulo, columnas, [valores for valores, _ in filas]


def escribir_excel(ruta, datos, lugar, resultados):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    libro = Workbook()
    libro.remove(libro.active)
    for titulo, columnas, filas in hojas_informe(datos, lugar, resultados):
        hoja = libro.create_sheet(titulo)
        hoja.append(columnas)
        for fila in filas:
            hoja.append(fila)
        hoja.freeze_panes = "B2"
        hoja.auto_filter.ref = hoja.dimensions
        for columna in hoja.columns:
            cabecera = columna[0]
            cabecera.font = Font(bold=True, color="FFFFFF")
            cabecera.fill = PatternFill("solid", fgColor="24516C")
            ancho = max(len(str(c.value or "")) for c in columna) + 4
            hoja.column_dimensions[get_column_letter(cabecera.column)].width = max(15, ancho)
            for celda in columna[1:]:
                if isinstance(celda.value, (int, float)):
                    celda.number_format = "0.######"
        if titulo == "Viento por apoyo":
            hoja.cell(hoja.max_row + 2, 1, NOTA_Y)
    libro.save(ruta)


def escribir_pdf(ruta, datos, lugar, resultados):
    import base64
    from io import BytesIO
    from xml.sax.saxutils import escape
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Table, TableStyle,
                                    Spacer, PageBreak, Image, KeepTogether)

    estilos = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(ruta), pagesize=A4, leftMargin=36, rightMargin=36,
                            topMargin=38, bottomMargin=38, title="Cálculo de cargas del filtro")
    contenido = []

    def parrafo(valor, estilo="BodyText"):
        texto = numero(valor) if isinstance(valor, (int, float)) else str(valor if valor is not None else "—")
        texto = escape(texto).replace("ρ", '<font name="Symbol">r</font>').replace("≈", '<font name="Symbol">≈</font>')
        return Paragraph(texto, estilos[estilo])

    for indice, (titulo, columnas, filas) in enumerate(hojas_informe(datos, lugar, resultados)):
        if indice:
            contenido.append(PageBreak())
        else:
            contenido.append(parrafo("Cálculo de cargas del filtro", "Title"))
        contenido.append(parrafo(titulo, "Heading1"))
        anchos = [(340, 175), (141, 79, 94, 94, 107), (154, 204, 95, 62), (95, 105, 105, 105, 105)][indice]
        matriz = [[parrafo(c, "Heading5") for c in columnas]]
        matriz.extend([parrafo(v) for v in fila] for fila in filas)
        tabla = Table(matriz, colWidths=anchos, repeatRows=1, hAlign="LEFT")
        tabla.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D6E6EF")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F6F8")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        contenido.append(tabla)
        if indice == 3:
            contenido.append(parrafo(NOTA_Y))
        if indice:
            contenido.extend([Spacer(1, 10), parrafo("Desarrollo de las fórmulas", "Heading2")])
            for valores, detalles in resultados[indice - 1]:
                bloque = [parrafo(valores[0], "Heading3")]
                for linea in detalles:
                    clave = clave_formula(linea)
                    if clave in IMAGENES_FORMULAS:
                        imagen = Image(BytesIO(base64.b64decode(IMAGENES_FORMULAS[clave])))
                        imagen.drawWidth *= 0.68
                        imagen.drawHeight *= 0.68
                        imagen.hAlign = "LEFT"
                        bloque.append(imagen)
                    bloque.append(parrafo(linea))
                contenido.append(KeepTogether(bloque))
    def pie(canvas, documento):
        canvas.setFont("Helvetica", 9)
        canvas.drawRightString(A4[0] - 38, 19, f"Página {documento.page}")
    doc.build(contenido, onFirstPage=pie, onLaterPages=pie)


def clave_formula(linea):
    expresion = linea.split(" = ", 2)[1].split(" (requiere")[0].split(" (sin")[0]
    if linea.startswith(("Presión = 0", "Succión = 0")):
        coef = "Cp" if linea.startswith("Presión") else "Cs"
        return f"M × {coef} / altura de apoyo"
    return expresion


def main():
    ventana = tk.Tk()
    ventana.title("Cálculo de cargas del filtro")
    tabs = ttk.Notebook(ventana)
    tabs.pack(fill="both", expand=True, padx=10, pady=10)
    entradas = {}
    for titulo, campos in [("Filtro", CAMPOS[:6]), ("Ambiente", CAMPOS[6:11]), ("Geometría", CAMPOS[11:])]:
        panel = ttk.Frame(tabs, padding=12)
        tabs.add(panel, text=titulo)
        for fila, (clave, etiqueta, inicial) in enumerate(campos):
            ttk.Label(panel, text=etiqueta).grid(row=fila, column=0, sticky="w", pady=5)
            valor = tk.StringVar(value=inicial)
            ttk.Entry(panel, textvariable=valor, width=14).grid(row=fila, column=1, padx=10)
            entradas[clave] = valor
        if titulo == "Geometría":
            mostrar_geometria(panel)
        if titulo == "Ambiente":
            ttk.Label(panel, text="Localización (informativa)").grid(row=6, column=0, sticky="w")
            lugar = ttk.Combobox(panel, values=("Exterior", "Interior"), state="readonly", width=12)
            lugar.current(0)
            lugar.grid(row=6, column=1)
    panel = ttk.Frame(tabs)
    tabs.add(panel, text="Resultados")
    estilo = ttk.Style(ventana)
    estilo.configure("Informe.Treeview", rowheight=32, font=("TkDefaultFont", 11))
    estilo.configure("Informe.Treeview.Heading", font=("TkDefaultFont", 10, "bold"))
    estado = tk.StringVar()
    ttk.Label(panel, textvariable=estado, foreground="#942e20").pack(anchor="w")
    grupos = ttk.Notebook(panel)
    grupos.pack(fill="both", expand=True)
    anchos = [(190, 90, 130, 115, 145), (195, 270, 105, 75), (90, 110, 110, 110, 110)]
    tablas = [Tabla(grupos, titulo, columnas, ancho, NOTA_Y if i == 2 else "")
              for i, ((titulo, columnas), ancho) in enumerate(zip(SECCIONES, anchos))]
    calculo_actual = None

    def actualizar(*_):
        nonlocal calculo_actual
        try:
            datos = {}
            for clave, etiqueta, _ in CAMPOS:
                try:
                    valor = float(entradas[clave].get().strip().replace(",", "."))
                    if not math.isfinite(valor) or valor < 0:
                        raise ValueError
                except ValueError:
                    raise ValueError(f"{etiqueta}: introduce un número mayor o igual a cero.") from None
                datos[clave] = valor
            resultados = calcular(datos)
            mensaje = ""
        except ValueError as error:
            mensaje = str(error)
        except OverflowError:
            mensaje = "El valor introducido es demasiado grande."
        calculo_actual = None if mensaje else (datos, resultados)
        estado.set(mensaje)
        for i, tabla in enumerate(tablas):
            tabla.cargar([] if mensaje else resultados[i])

    for variable in entradas.values():
        variable.trace_add("write", actualizar)
    actualizar()
    def exportar(extension, escribir):
        if calculo_actual is None:
            messagebox.showerror("Revisa los datos", estado.get(), parent=ventana)
            return
        destino = filedialog.asksaveasfilename(parent=ventana, defaultextension=extension,
                    initialfile="Calculo_filtro" + extension,
                    filetypes=[(extension[1:].upper(), "*" + extension)])
        if not destino:
            return
        temporal = None
        try:
            with NamedTemporaryFile(dir=Path(destino).parent, suffix=extension, delete=False) as archivo:
                temporal = Path(archivo.name)
            datos, resultados = calculo_actual
            escribir(temporal, datos, lugar.get(), resultados)
            temporal.replace(destino)
        except ImportError:
            paquete = "openpyxl" if extension == ".xlsx" else "reportlab"
            messagebox.showerror("Falta una dependencia", f"Ejecuta: python -m pip install {paquete}", parent=ventana)
        except Exception as error:
            messagebox.showerror("Error al exportar", str(error), parent=ventana)
        else:
            messagebox.showinfo("Exportación completada", f"Archivo guardado en\n{destino}", parent=ventana)
        finally:
            if temporal is not None:
                temporal.unlink(missing_ok=True)

    acciones = ttk.Frame(ventana)
    acciones.pack(pady=(0, 10))
    ttk.Button(acciones, text="Ver resultados", command=lambda: tabs.select(panel)).pack(side="left", padx=4)
    for texto, extension, funcion in [("Exportar Excel", ".xlsx", escribir_excel),
                                      ("Exportar PDF", ".pdf", escribir_pdf)]:
        ttk.Button(acciones, text=texto, command=lambda e=extension, f=funcion: exportar(e, f)).pack(side="left", padx=4)
    ventana.mainloop()


if __name__ == "__main__":
    main()
