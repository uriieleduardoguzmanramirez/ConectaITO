import unittest
import pandas as pd
from indicadores import validar, ponderado, historico_comparable, bounds
from archivos import ROOT, leer_csv
class Pruebas(unittest.TestCase):
    def setUp(self): self.raw=leer_csv(ROOT/'datos'/'referencia_documentada.csv')
    def test_referencia(self):
        d,r,_=validar(self.raw); self.assertEqual(r['aceptados'],2); self.assertEqual(d.pruebas.sum(),132); self.assertEqual(d.quadkey.iloc[0],'0233103320312122'); self.assertAlmostEqual(ponderado(d,'descarga_mbps'),(113.262*115+79.361*17)/132)
    def test_duplicados(self):
        d,r,_=validar(pd.concat([self.raw,self.raw.iloc[:1]],ignore_index=True)); self.assertEqual(r['duplicados'],1); self.assertEqual(len(d),2)
    def test_invalidos(self):
        x=self.raw.copy(); x.loc[0,'descarga_mbps']='-1'; x.loc[1,'trimestre']='5'; d,r,_=validar(x); self.assertEqual(r['rechazados'],2); self.assertTrue(d.empty)
    def test_conflicto(self):
        x=self.raw.iloc[:1].copy(); x.loc[0,'descarga_mbps']='999'; d,r,_=validar(pd.concat([self.raw,x],ignore_index=True)); self.assertEqual(r['conflictos'],2); self.assertEqual(len(d),1)
    def test_latencia_nula(self):
        x=self.raw.copy(); x.loc[0,'latencia_ms']=None; d,_,_=validar(x); self.assertEqual(ponderado(d,'latencia_ms'),40)
    def test_historico(self):
        d,_,_=validar(self.raw); self.assertTrue(historico_comparable(d,'descarga_mbps').empty)
        x=self.raw.copy(); x['trimestre']='2'; d,_,_=validar(pd.concat([self.raw,x],ignore_index=True)); self.assertEqual(len(historico_comparable(d,'descarga_mbps')),2)
    def test_geografia(self):
        w,s,e,n=bounds('0233103320312122'); self.assertAlmostEqual(w,-96.74560547,places=6); self.assertTrue(s<17.0782755<n and w<-96.74481138<e)
if __name__=='__main__': unittest.main()
