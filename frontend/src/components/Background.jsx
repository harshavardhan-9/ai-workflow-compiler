import React, { useEffect, useRef } from 'react';
import * as THREE from 'three';

const Background = () => {
  const mountRef = useRef(null);

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;

    // Scene setup
    const scene = new THREE.Scene();
    
    // Camera setup
    const camera = new THREE.PerspectiveCamera(75, window.innerWidth / window.innerHeight, 0.1, 1000);
    camera.position.z = 100;

    // Renderer setup
    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.setPixelRatio(window.devicePixelRatio);
    mount.appendChild(renderer.domElement);

    // Nodes (20 faint nodes)
    const numNodes = 20;
    const nodes = [];
    const geometry = new THREE.SphereGeometry(1.5, 16, 16);
    const material = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.15 });

    for (let i = 0; i < numNodes; i++) {
      const mesh = new THREE.Mesh(geometry, material);
      
      // Random position in space
      mesh.position.x = (Math.random() - 0.5) * 200;
      mesh.position.y = (Math.random() - 0.5) * 200;
      mesh.position.z = (Math.random() - 0.5) * 100;

      scene.add(mesh);

      // Random velocity vector
      const velocity = new THREE.Vector3(
        (Math.random() - 0.5) * 0.1,
        (Math.random() - 0.5) * 0.1,
        (Math.random() - 0.5) * 0.1
      );

      nodes.push({ mesh, velocity });
    }

    // Lines geometry (dynamic)
    const MAX_LINES = numNodes * (numNodes - 1) / 2;
    const linePositions = new Float32Array(MAX_LINES * 6);
    const lineGeometry = new THREE.BufferGeometry();
    lineGeometry.setAttribute('position', new THREE.BufferAttribute(linePositions, 3));
    
    // Glowing indigo line: #6366f1
    const lineMaterial = new THREE.LineBasicMaterial({ 
      color: 0x6366f1, 
      transparent: true, 
      opacity: 0.1 
    });
    
    const linesMesh = new THREE.LineSegments(lineGeometry, lineMaterial);
    scene.add(linesMesh);

    // Handle Resize
    const handleResize = () => {
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);
    };
    window.addEventListener('resize', handleResize);

    let animationFrameId;
    let time = 0;

    const animate = () => {
      animationFrameId = requestAnimationFrame(animate);
      time += 0.01;

      // Pulse opacity between 0.05 and 0.2 on a sine wave
      const pulseOpacity = 0.05 + ((Math.sin(time * 2) + 1) / 2) * 0.15;
      lineMaterial.opacity = pulseOpacity;

      // Move nodes and wrap around
      nodes.forEach(node => {
        node.mesh.position.add(node.velocity);
        
        // Wrap edges to keep them in view
        if (node.mesh.position.x > 100) node.mesh.position.x = -100;
        if (node.mesh.position.x < -100) node.mesh.position.x = 100;
        if (node.mesh.position.y > 100) node.mesh.position.y = -100;
        if (node.mesh.position.y < -100) node.mesh.position.y = 100;
        if (node.mesh.position.z > 50) node.mesh.position.z = -50;
        if (node.mesh.position.z < -50) node.mesh.position.z = 50;
      });

      // Update lines between nodes (connect all or closer ones)
      let lineIndex = 0;
      for (let i = 0; i < numNodes; i++) {
        for (let j = i + 1; j < numNodes; j++) {
            const distance = nodes[i].mesh.position.distanceTo(nodes[j].mesh.position);
            // Connect nodes if they are somewhat close to avoid visual clutter
            if (distance < 70) {
              linePositions[lineIndex++] = nodes[i].mesh.position.x;
              linePositions[lineIndex++] = nodes[i].mesh.position.y;
              linePositions[lineIndex++] = nodes[i].mesh.position.z;

              linePositions[lineIndex++] = nodes[j].mesh.position.x;
              linePositions[lineIndex++] = nodes[j].mesh.position.y;
              linePositions[lineIndex++] = nodes[j].mesh.position.z;
            }
        }
      }
      
      // Update geometry draw range
      lineGeometry.setDrawRange(0, lineIndex / 3);
      lineGeometry.attributes.position.needsUpdate = true;

      renderer.render(scene, camera);
    };

    animate();

    // Cleanup
    return () => {
      window.removeEventListener('resize', handleResize);
      cancelAnimationFrame(animationFrameId);
      if (mount.contains(renderer.domElement)) {
          mount.removeChild(renderer.domElement);
      }
      geometry.dispose();
      material.dispose();
      lineGeometry.dispose();
      lineMaterial.dispose();
      renderer.dispose();
    };
  }, []);

  return (
    <div 
      ref={mountRef} 
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        width: '100vw',
        height: '100vh',
        zIndex: 0,
        pointerEvents: 'none',
      }}
    />
  );
};

export default Background;
