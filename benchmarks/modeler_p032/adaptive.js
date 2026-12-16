// For these static arena exports only, one camera, no additional passes.
import {Matrix4} from 'three'
import {staticVisibility as quick} from '../modeler_p031/visibility.js'
import {staticVisibility as precise} from './visibility.js'
export function adaptiveVisibility(scene){
  const cheap=quick(scene), exact=precise(scene),lastWorld=new Matrix4(),lastProj=new Matrix4()
  let active=null,count=0,previous=null
  function reset(){
    active?.reset()
    active=null
    previous=null
  }
  function update(cam){
    cam.updateMatrixWorld(true)
    const same=previous===cam&&lastWorld.equals(cam.matrixWorld)&&lastProj.equals(cam.projectionMatrix)
    if(same&&active===exact)return count
    const target=same?exact:cheap
    if(active!==target)active?.reset()
    lastWorld.copy(cam.matrixWorld);lastProj.copy(cam.projectionMatrix);previous=cam
    active=target
    count=target.update(cam)
    return count
  }
  return {reset,update}
}
