from django.db import models

# Create your models here.
class Personaje(models.Model):
    nombre = models.CharField(max_length=50)
    x = models.IntegerField(default=50)
    y = models.IntegerField(default=50)
    velocidad = models.IntegerField(default=25)
    direccion = models.CharField(max_length=1)
    imagen = models.ImageField(upload_to='static') # En prod no hacer esto, usar un bucket
    
    def __str__(self):
        return f"{self.nombre} {self.id}"
    
class PersonajeSeleccionado(models.Model):
    seleccionado = models.ForeignKey('Personaje', on_delete=models.CASCADE)


class Bala(models.Model):
    personaje = models.ForeignKey('Personaje', on_delete=models.CASCADE)
    x = models.IntegerField(default=50)
    y = models.IntegerField(default=50)
    velocidad = models.IntegerField(default=50)
    talla = models.IntegerField(default=5)
    direccion = models.CharField(max_length=1)

class asteroide(models.Model):
    Personaje = models.ForeignKey('Personaje', on_delete=models.CASCADE)
    x = models.IntegerField(default=0)
    y = models.IntegerField(default=0)
    talla = models.IntegerField(default=40)
    vx = models.IntegerField(default=0)
    vy = models.IntegerField(default=0)
    imagen = models.ImageField(upload_to='static')